"""The only file that calls Claude.

Every reply is saved, so asking the same thing again is free. Every paid call is logged with
its tokens and cost. A call that could break a spending limit is refused before it is sent.
"""
import hashlib
import json
import time
from datetime import datetime, timezone

import anthropic

from crossword import config
from crossword.news import DATA, read_api_key


class AiError(Exception):
    """Claude could not be used, or its reply was unusable."""


class BudgetError(AiError):
    """The next call could go over a spending limit."""


class Claude:
    """One run for one news day. It keeps count of what the run has spent."""

    def __init__(self, news_date, data_dir=DATA, client=None, limit=None, tag=""):
        self.news_date = str(news_date)
        self.data_dir = data_dir
        self.tag = tag  # names a training round, so its cost survives a crash
        self.spent = usage_of(tag, data_dir)["cost_usd"] if tag else 0.0  # dollars
        self.limit = limit or config.RUN_LIMIT
        self._client = client  # tests pass a fake one

    def ask(self, label, model, system, prompt, schema, max_tokens, shared="", game=""):
        """Send one request and return the reply as a dict that follows the schema.

        shared: long text that several calls repeat. It is cached, so repeats cost 5-10%.
        game: which game a move belongs to. It is not sent. It keeps two games from sharing
        saved replies, while a game that was cut short can still continue for free.
        """
        content = [{"type": "text", "text": prompt}]
        if shared:
            content.insert(0, {"type": "text", "text": shared,
                               "cache_control": {"type": "ephemeral"}})
        request = {
            "model": model,
            "max_tokens": max_tokens,
            "system": system,
            "messages": [{"role": "user", "content": content}],
            "output_config": {"format": {"type": "json_schema", "schema": schema}, "effort": "low"},
            "thinking": {"type": config.THINKING[model]},
        }

        # The file name is a fingerprint of the whole request: any change means a new call.
        fingerprint = hashlib.sha256((json.dumps(request, sort_keys=True) + game).encode()).hexdigest()
        saved = self.data_dir / self.news_date / "ai" / f"{fingerprint[:20]}.json"
        if saved.exists():
            return json.loads(saved.read_text(encoding="utf-8"))

        self._check_limits(model, len(system) + len(shared) + len(prompt), max_tokens)
        started = time.monotonic()
        response = self._send(request)
        # Log the cost first: a reply we cannot use still costs money.
        self._log(label, model, response.usage, time.monotonic() - started, response.stop_reason)
        if response.stop_reason != "end_turn":
            raise AiError(f"{label}: Claude stopped early ({response.stop_reason})")
        text = next(block.text for block in response.content if block.type == "text")
        answer = json.loads(text)
        saved.parent.mkdir(parents=True, exist_ok=True)
        saved.write_text(json.dumps(answer, indent=1, ensure_ascii=False), encoding="utf-8")
        return answer

    def _check_limits(self, model, characters, max_tokens):
        """Refuse the call if its highest possible cost could break a limit."""
        tokens = characters / config.CHARACTERS_PER_TOKEN
        if model == config.CHECKER_MODEL and tokens > 100_000:
            raise AiError("this prompt is over 100,000 tokens, where Haiku costs 5 times more")
        price = config.PRICES[model]
        worst = (tokens * price["cache_write"] + max_tokens * price["output"]) / 1_000_000
        if self.spent + worst > self.limit:
            raise BudgetError(f"this run has spent ${self.spent:.3f} and the next call could "
                              f"pass the ${self.limit:.2f} limit")
        total = project_total(self.data_dir)
        if total + worst > config.PROJECT_LIMIT:
            raise BudgetError(f"the project has spent ${total:.3f} and the next call could "
                              f"pass the ${config.PROJECT_LIMIT:.2f} limit")

    def _send(self, request):
        if self._client is None:
            self._client = anthropic.Anthropic(api_key=read_api_key("ANTHROPIC_API_KEY"))
        try:
            return self._client.messages.create(**request)
        except anthropic.AuthenticationError:
            raise AiError("Anthropic did not accept the API key in .env") from None
        except anthropic.RateLimitError:
            raise AiError("too many requests to Anthropic; try again in a minute") from None
        except anthropic.APIStatusError as error:
            raise AiError(f"Anthropic answered {error.status_code}: {error.message}") from None
        except anthropic.APIConnectionError:
            raise AiError("could not reach Anthropic") from None

    def _log(self, label, model, usage, seconds, stop_reason):
        cost = cost_of(model, usage)
        self.spent += cost
        entry = {
            "time_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "news_date": self.news_date,
            "step": label,
            "tag": self.tag,
            "model": model,
            "input_tokens": usage.input_tokens,
            "cache_write_tokens": usage.cache_creation_input_tokens or 0,
            "cache_read_tokens": usage.cache_read_input_tokens or 0,
            "output_tokens": usage.output_tokens,
            "seconds": round(seconds, 1),
            "stop_reason": stop_reason,
            "cost_usd": round(cost, 6),
        }
        self.data_dir.mkdir(parents=True, exist_ok=True)
        with (self.data_dir / "ai_log.jsonl").open("a", encoding="utf-8") as log:
            log.write(json.dumps(entry) + "\n")


def cost_of(model, usage):
    """Dollars for one reply, from the token counts Anthropic reports."""
    price = config.PRICES[model]
    return (usage.input_tokens * price["input"]
            + (usage.cache_creation_input_tokens or 0) * price["cache_write"]
            + (usage.cache_read_input_tokens or 0) * price["cache_read"]
            + usage.output_tokens * price["output"]) / 1_000_000


def usage_of(tag, data_dir=DATA):
    """Calls, tokens, seconds and dollars logged under one tag."""
    log = data_dir / "ai_log.jsonl"
    lines = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
    calls = [e for e in map(json.loads, lines) if e.get("tag") == tag]
    return {
        "calls": len(calls),
        "input_tokens": sum(e["input_tokens"] + e["cache_write_tokens"] + e["cache_read_tokens"]
                            for e in calls),
        "output_tokens": sum(e["output_tokens"] for e in calls),
        "seconds": round(sum(e["seconds"] for e in calls), 1),
        "cost_usd": round(sum(e["cost_usd"] for e in calls), 6),
    }


def spent_under(prefix, data_dir=DATA):
    """Dollars logged under every tag that starts this way, such as all rounds of one run."""
    log = data_dir / "ai_log.jsonl"
    lines = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
    return sum(e["cost_usd"] for e in map(json.loads, lines) if e.get("tag", "").startswith(prefix))


def project_total(data_dir=DATA):
    """Dollars spent by every logged call so far."""
    log = data_dir / "ai_log.jsonl"
    if not log.exists():
        return 0.0
    return sum(json.loads(line)["cost_usd"]
               for line in log.read_text(encoding="utf-8").splitlines())
