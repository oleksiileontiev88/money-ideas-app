import sys, os, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import collect as c

def it(title, points=50, comments=30, source="Reddit r/sidehustle"):
    return {"title": title, "url": "u", "discuss": "u", "source": source, "points": points, "comments": comments, "ts": 0}

def test_ad_is_dropped():
    assert c.score(it("Get rich guru secret method: made $10k a month")) is None

def test_proof_and_cheap_rank_higher():
    a = c.score(it("I made $3,200 in revenue per month freelancing with just a laptop"))
    b = c.score(it("Thinking about a side hustle maybe, any ideas for a month?"))
    assert a and b and a[0] > b[0] and a[2]["proof"] and a[2]["cheap"]

def test_money_amount():
    assert c.money_amount("made $2.5k and $10,000") == 10000
    assert c.money_amount("sold for $1M") == 1_000_000

def test_build_dedup_and_top():
    now = time.time()
    items = [it("I made $3,200 in revenue per month freelancing"), it("I made $3,200 in revenue per month freelancing!")]
    out = c.build(items, now)
    assert len(out) == 1
    d = c.merge({}, out, now, [])
    assert d["today"] and d["real"] == [out[0]["id"]]

def test_category():
    assert c.category("Selling on Etsy made $500")[0] == "ecom"

def test_parse_rss_and_atom():
    rss = b"<rss><channel><item><title>I made $900 a month</title><link>http://a</link></item></channel></rss>"
    atom = b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Side hustle $500 profit</title><link href="http://b"/></entry></feed>'
    assert c.parse_feed(rss, "Medium", 0)[0]["url"] == "http://a"
    assert c.parse_feed(atom, "X", 0)[0]["url"] == "http://b"
