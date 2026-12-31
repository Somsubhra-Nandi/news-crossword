"""Made-up words, clues and sources for the demo and tests. None of this is real news."""

TEST_DATE = "2000-01-01"  # deliberately not a real puzzle date

_WORDS = [
    ("WICKET", "sports", "It fell to the final ball of a made-up match"),
    ("MEDAL", "sports", "Imaginary sprinter wore one home from the games"),
    ("STADIUM", "sports", "Invented city opened one with 40,000 seats"),
    ("COACH", "sports", "Fictional team replaced theirs at half-time"),
    ("TROPHY", "sports", "Silver prize dropped during a pretend parade"),
    ("RELAY", "sports", "Four runners shared this made-up race win"),
    ("KEEPER", "sports", "Gloved player who saved three spot kicks"),
    ("PENALTY", "sports", "Late kick from the spot settled the pretend final"),
    ("ALBUM", "entertainment", "Surprise midnight release with 11 invented songs"),
    ("ACTOR", "entertainment", "Imaginary film star now directing"),
    ("SINGER", "entertainment", "Pretend vocalist who added five tour dates"),
    ("TRAILER", "entertainment", "Two-minute preview of a film that does not exist"),
    ("CONCERT", "entertainment", "Live music night moved indoors by made-up rain"),
    ("COMEDY", "entertainment", "Funny film genre that topped a fictional chart"),
    ("STUDIO", "entertainment", "Invented film company's new home"),
    ("DANCER", "entertainment", "Ballet performer who won a pretend talent show"),
    ("BUDGET", "current_affairs", "Imaginary city's yearly spending plan"),
    ("MERGER", "current_affairs", "Deal joining two made-up airlines"),
    ("ELECTION", "current_affairs", "Fictional island held this vote on Sunday"),
    ("TARIFF", "current_affairs", "Import tax dropped by an invented country"),
    ("SENATE", "current_affairs", "Upper house that passed a pretend bill"),
    ("ROBOT", "current_affairs", "Machine that served tea at a made-up tech fair"),
    ("STARTUP", "current_affairs", "Young invented company that raised money"),
    ("TREATY", "current_affairs", "Pact signed by two fictional nations"),
    ("COMET", "other", "Icy visitor seen in an imaginary night sky"),
    ("TIGER", "other", "Striped cat spotted in an invented forest"),
    ("BRIDGE", "other", "River crossing reopened in a pretend town"),
    ("MUSEUM", "other", "Place showing a made-up king's crown"),
]

# answer -> clue, topic and source, in the shape make_puzzle expects
TEST_CLUES = {
    answer: {
        "clue": clue,
        "topic": topic,
        "source": {
            "title": f"[TEST DATA] Made-up {topic} story {number}",
            "url": f"https://example.com/test-data/story-{number}",
            "published_date": TEST_DATE,
        },
    }
    for number, (answer, topic, clue) in enumerate(_WORDS, start=1)
}
