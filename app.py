import html
import math
import re
from datetime import datetime, timezone
from difflib import SequenceMatcher
from urllib.parse import quote_plus

import feedparser
import pandas as pd
import requests
import streamlit as st


st.set_page_config(
    page_title="Ardy Financial Intelligence",
    page_icon="🌍",
    layout="wide",
)

st.title("🌍 Ardy Financial-News Intelligence — v3.1")
st.caption(
    "Global financial-news monitoring with relevance, materiality, source quality, "
    "novelty, confirmation, content type, evidence status, and priority scoring."
)

REQUEST_HEADERS = {
    "User-Agent": "ArdyFinancialIntelligence/3.1 personal research dashboard"
}

TOPIC_PRESETS = {
    "Markets": 'stocks OR equities OR "stock market" OR bonds OR treasury OR investing',
    "Economy": 'economy OR inflation OR "interest rates" OR employment OR GDP OR recession',
    "Semiconductors": (
        "semiconductor OR chips OR foundry OR wafer OR Nvidia OR AMD OR Intel "
        "OR TSMC OR Micron"
    ),
    "Energy": 'oil OR "natural gas" OR renewable energy OR nuclear OR energy markets',
    "Banking": "banks OR banking OR credit OR lending OR financial regulation",
    "Africa": "Africa AND investment OR infrastructure OR mining OR energy OR industrialization",
    "Geopolitics": 'sanctions OR tariffs OR "trade restrictions" OR conflict OR "shipping disruption"',
    "Custom": "",
}

REGION_TERMS = {
    "Worldwide": "",
    "United States": '"United States" OR USA OR America OR "Federal Reserve" OR "Wall Street"',
    "Europe": 'Europe OR "European Union" OR ECB OR Germany OR France OR "United Kingdom"',
    "Africa": 'Africa OR African OR Nigeria OR "South Africa" OR Congo OR Gabon OR Rwanda',
    "Asia": 'Asia OR China OR Japan OR India OR "South Korea" OR Taiwan',
    "Middle East": '"Middle East" OR "Saudi Arabia" OR UAE OR Israel OR Iran',
    "Latin America": '"Latin America" OR Brazil OR Mexico OR Argentina OR Chile',
}

EVENT_RULES = {
    "Bankruptcy or Default": ["bankruptcy", "chapter 11", "debt default", "insolvency"],
    "Merger or Acquisition": ["merger", "acquisition", "acquire", "takeover", "buyout"],
    "Fraud or Investigation": ["fraud", "accounting investigation", "criminal investigation", "misconduct"],
    "Earnings and Guidance": ["earnings", "quarterly results", "revenue", "profit", "guidance", "eps"],
    "Technical or Product Risk": [
        "overheating", "temperature sensor", "temperature issue", "defect",
        "failure", "recall", "throttling", "reliability issue", "malfunction",
        "security flaw", "vulnerability",
    ],
    "Regulation or Legal": [
        "regulation", "regulator", "antitrust", "lawsuit", "legal action",
        "compliance", "export controls", "court ruling",
    ],
    "Supply Chain": [
        "supply chain", "shortage", "shipment delay", "supplier issue",
        "inventory shortage", "production delay", "logistics disruption",
    ],
    "Capital Spending": [
        "capex", "capital expenditure", "new factory", "new plant",
        "factory expansion", "manufacturing expansion", "fab construction",
        "capacity expansion",
    ],
    "Workforce": ["layoff", "job cuts", "hiring", "workforce reduction", "headcount"],
    "Management": [
        "chief executive", "ceo", "chief financial officer", "cfo",
        "executive departure", "resigned", "appointed", "management change",
    ],
    "Product Launch": [
        "product launch", "new product", "introduced", "unveiled",
        "new chip", "next-generation", "new platform",
    ],
    "Partnership or Contract": [
        "partnership", "strategic partnership", "contract award",
        "customer agreement", "supplier agreement", "collaboration",
    ],
    "Valuation or Analyst Opinion": [
        "valuation", "p/e", "price target", "overvalued", "undervalued",
        "market cap", "stock forecast", "buy rating", "sell rating",
        "analyst rating",
    ],
    "Macroeconomics": [
        "inflation", "interest rate", "federal reserve", "central bank",
        "gdp", "unemployment", "recession", "economic growth",
    ],
    "Geopolitical Risk": [
        "sanction", "war", "military conflict", "tariff", "trade restriction",
        "export ban", "shipping disruption", "border conflict",
    ],
    "Corporate History or Event": [
        "anniversary", "history", "years of partnership",
        "conference appearance", "public event", "celebration", "keynote event",
    ],
}

SOURCE_TIERS = {
    "reuters": 10,
    "associated press": 10,
    "ap news": 10,
    "sec.gov": 10,
    "bloomberg": 9,
    "financial times": 9,
    "wall street journal": 9,
    "barron's": 8,
    "cnbc": 8,
    "bbc": 8,
    "forbes": 7,
    "cnn": 7,
    "yahoo finance": 7,
    "marketwatch": 7,
    "investor's business daily": 6,
    "tom's hardware": 6,
    "techcrunch": 6,
    "the motley fool": 5,
    "seeking alpha": 5,
    "nvidia developer": 5,
}

BASE_MATERIALITY = {
    "Bankruptcy or Default": 10,
    "Merger or Acquisition": 9,
    "Fraud or Investigation": 9,
    "Earnings and Guidance": 8,
    "Technical or Product Risk": 7,
    "Regulation or Legal": 7,
    "Supply Chain": 7,
    "Capital Spending": 6,
    "Workforce": 6,
    "Management": 5,
    "Product Launch": 5,
    "Partnership or Contract": 5,
    "Valuation or Analyst Opinion": 4,
    "Macroeconomics": 6,
    "Geopolitical Risk": 7,
    "Corporate History or Event": 2,
    "General News": 2,
}

WHY_IT_MATTERS = {
    "Bankruptcy or Default": "Could threaten shareholder value, debt repayment, suppliers, employees, and continued operations.",
    "Merger or Acquisition": "Could change company scale, debt, market share, cost structure, and strategic direction.",
    "Fraud or Investigation": "Could create legal costs, fines, management disruption, and financial-statement uncertainty.",
    "Earnings and Guidance": "May directly change expectations for revenue, margins, cash flow, valuation, and growth.",
    "Technical or Product Risk": "Could affect product reliability, customer confidence, warranty costs, sales, and reputation.",
    "Regulation or Legal": "May create fines, restrictions, compliance costs, litigation exposure, or reduced market access.",
    "Supply Chain": "May affect production, delivery schedules, costs, inventory, and the ability to satisfy demand.",
    "Capital Spending": "May indicate expected demand, added capacity, strategic expansion, or higher near-term spending.",
    "Workforce": "May indicate restructuring, cost pressure, automation, weaker demand, or preparation for growth.",
    "Management": "Leadership changes may affect strategy, execution, culture, capital allocation, and confidence.",
    "Product Launch": "May influence revenue, pricing power, market share, adoption, and competitive position.",
    "Partnership or Contract": "May create revenue, improve distribution, strengthen technology, or open new markets.",
    "Valuation or Analyst Opinion": "May affect sentiment, but often reflects opinion rather than a direct business change.",
    "Macroeconomics": "May affect borrowing costs, demand, currencies, growth, and market valuations.",
    "Geopolitical Risk": "May disrupt trade, supply chains, energy prices, production, customers, or market access.",
    "Corporate History or Event": "Usually useful for context, with limited immediate effect on financial performance.",
    "General News": "The financial mechanism is unclear and needs more evidence.",
}


def clean_text(value):
    if not value:
        return ""
    value = html.unescape(str(value))
    value = re.sub(r"<[^>]+>", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def remove_source_suffix(title):
    parts = clean_text(title).rsplit(" - ", 1)
    return parts[0].strip() if len(parts) == 2 else clean_text(title)


def normalize_text(value):
    value = clean_text(value).lower()
    value = re.sub(r"[^a-z0-9\s]", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def normalize_title(title):
    return normalize_text(remove_source_suffix(title))


def title_similarity(title_a, title_b):
    return SequenceMatcher(None, normalize_title(title_a), normalize_title(title_b)).ratio()


QUERY_STOPWORDS = {
    "or", "and", "not", "the", "a", "an", "of", "in", "on", "for", "to",
    "with", "stocks", "stock", "market", "markets", "investing", "investment", "news",
}


def extract_query_terms(query):
    quoted_phrases = re.findall(r'"([^"]+)"', query)
    query_without_quotes = re.sub(r'"[^"]+"', " ", query)
    raw_words = re.findall(r"[A-Za-z0-9&.-]+", query_without_quotes)

    terms = []

    for phrase in quoted_phrases:
        phrase = normalize_text(phrase)
        if phrase and phrase not in QUERY_STOPWORDS:
            terms.append(phrase)

    for word in raw_words:
        word = normalize_text(word)
        if word and word not in QUERY_STOPWORDS and len(word) >= 2:
            terms.append(word)

    return list(dict.fromkeys(terms))


def calculate_relevance(title, description, query_terms):
    if not query_terms:
        return 5

    title_text = normalize_text(title)
    description_text = normalize_text(description)

    title_matches = [term for term in query_terms if term in title_text]
    description_matches = [term for term in query_terms if term in description_text]
    total_terms = len(query_terms)

    if len(title_matches) == total_terms:
        score = 10
    elif len(title_matches) >= max(1, math.ceil(total_terms * 0.6)):
        score = 9
    elif title_matches and description_matches:
        score = 8
    elif title_matches:
        score = 7
    elif len(description_matches) >= max(1, math.ceil(total_terms * 0.5)):
        score = 6
    elif description_matches:
        score = 4
    else:
        score = 1

    company_separators = (
        title_text.count(",")
        + title_text.count(" and ")
        + title_text.count(" or ")
    )

    if company_separators >= 3:
        score -= 3
    elif company_separators == 2:
        score -= 2
    elif company_separators == 1:
        score -= 1

    roundup_phrases = [
        "stocks to buy", "top stocks", "market roundup", "dow jones futures",
        "stock market today", "buy points", "watch list", "best stocks",
    ]

    if any(phrase in title_text for phrase in roundup_phrases):
        score -= 2

    return max(1, min(score, 10))


def classify_event(title, description):
    text = normalize_text(f"{title} {description}")
    for event_name, keywords in EVENT_RULES.items():
        if any(normalize_text(keyword) in text for keyword in keywords):
            return event_name
    return "General News"


def classify_content_type(title, description):
    text = normalize_text(f"{title} {description}")

    official_phrases = [
        "press release", "sec filing", "form 8 k", "form 10 q",
        "form 10 k", "company announcement", "investor relations",
    ]
    opinion_phrases = [
        "stocks to buy", "best stocks", "price target", "forecast",
        "why this stock", "could soar", "should you buy", "buy now",
        "top pick", "undervalued", "overvalued", "can slim", "analyst opinion",
    ]

    if any(phrase in text for phrase in official_phrases):
        return "Official or Primary Source"
    if any(phrase in text for phrase in opinion_phrases):
        return "Opinion or Analysis"
    return "Reported News"


def source_quality_score(source):
    source_lower = source.lower()
    for source_name, score in SOURCE_TIERS.items():
        if source_name in source_lower:
            return score
    return 5


def materiality_score(title, description, event_type):
    text = normalize_text(f"{title} {description}")
    score = BASE_MATERIALITY.get(event_type, 2)

    strong_phrases = {
        3: ["bankruptcy", "guidance cut", "earnings miss", "factory closure", "export ban"],
        2: ["guidance raised", "earnings beat", "production halt", "mass layoffs", "supply shortage"],
        1: ["new factory", "capacity expansion", "price target", "new product", "partnership", "investment"],
    }

    for weight, phrases in strong_phrases.items():
        if any(normalize_text(phrase) in text for phrase in phrases):
            score += weight

    if event_type == "Corporate History or Event":
        score = min(score, 3)
    if event_type == "Valuation or Analyst Opinion":
        score = min(score, 6)

    return min(score, 10)


def parse_published_date(value):
    parsed = pd.to_datetime(value, errors="coerce", utc=True)
    if pd.isna(parsed):
        return None
    return parsed.to_pydatetime()


def novelty_score(published, duplicate_count):
    published_date = parse_published_date(published)

    if published_date is None:
        score = 4
    else:
        age_hours = max(
            0,
            (datetime.now(timezone.utc) - published_date).total_seconds() / 3600,
        )
        if age_hours <= 6:
            score = 10
        elif age_hours <= 12:
            score = 9
        elif age_hours <= 24:
            score = 8
        elif age_hours <= 48:
            score = 7
        elif age_hours <= 72:
            score = 6
        elif age_hours <= 168:
            score = 5
        else:
            score = 3

    if duplicate_count >= 5:
        score -= 2
    elif duplicate_count >= 3:
        score -= 1

    return max(1, min(score, 10))


def confirmation_score(source_count):
    if source_count >= 6:
        return 10
    if source_count == 5:
        return 9
    if source_count == 4:
        return 8
    if source_count == 3:
        return 7
    if source_count == 2:
        return 5
    return 2


def evidence_status(content_type, source_count, source_quality):
    if content_type == "Official or Primary Source":
        return "Officially confirmed"
    if content_type == "Opinion or Analysis":
        return "Opinion / Analysis"
    if source_count >= 3 and source_quality >= 7:
        return "Multi-source confirmed"
    if source_count >= 2:
        return "Developing"
    return "Single-source claim"


def priority_score(
    relevance,
    materiality,
    source_quality,
    novelty,
    confirmation,
    content_type,
):
    score = (
        relevance * 0.35
        + materiality * 0.30
        + source_quality * 0.15
        + novelty * 0.10
        + confirmation * 0.10
    )

    if content_type == "Opinion or Analysis":
        score -= 1.0

    return round(max(1.0, min(score, 10.0)), 1)


def priority_label(score):
    if score >= 8.5:
        return "Critical"
    if score >= 7.0:
        return "High"
    if score >= 5.5:
        return "Moderate"
    if score >= 4.0:
        return "Low"
    return "Very Low"


def confidence_percentage(relevance, source_quality, confirmation):
    score = relevance * 4 + source_quality * 3 + confirmation * 3
    return min(95, max(20, score))


def research_action(score, event_type, evidence):
    if evidence == "Opinion / Analysis":
        return (
            "Treat this as commentary, not confirmation. Verify the underlying facts "
            "with filings, official statements, or stronger reporting."
        )
    if score >= 8.5:
        return (
            "Investigate immediately. Verify with an official filing, company statement, "
            "earnings transcript, or several high-quality sources."
        )
    if score >= 7.0:
        return (
            "Review today. Determine whether this changes the investment thesis, "
            "financial forecast, or risk assessment."
        )
    if score >= 5.5:
        return (
            "Place on the research watchlist and look for stronger confirmation "
            "or additional financial details."
        )
    if event_type == "Corporate History or Event":
        return "Low immediate priority. Useful mainly for company background or context."
    return (
        "Monitor only. Do not spend significant research time unless stronger evidence "
        "or financial consequences emerge."
    )


@st.cache_data(ttl=600, show_spinner=False)
def fetch_google_news(query, maximum_articles=75):
    rss_url = (
        "https://news.google.com/rss/search?"
        f"q={quote_plus(query)}&hl=en-US&gl=US&ceid=US:en"
    )
    feed = feedparser.parse(rss_url)
    records = []

    for entry in feed.entries[:maximum_articles]:
        source = "Unknown source"
        if hasattr(entry, "source"):
            source = entry.source.get("title", "Unknown source")

        records.append(
            {
                "title": clean_text(entry.get("title", "")),
                "description": clean_text(entry.get("summary", "")),
                "url": entry.get("link", ""),
                "source": clean_text(source),
                "published": entry.get("published", ""),
                "provider": "Google News RSS",
            }
        )

    return records


@st.cache_data(ttl=900, show_spinner=False)
def fetch_gdelt(query, maximum_articles=35):
    endpoint = "https://api.gdeltproject.org/api/v2/doc/doc"
    params = {
        "query": query,
        "mode": "ArtList",
        "maxrecords": maximum_articles,
        "format": "json",
        "sort": "HybridRel",
        "timespan": "24h",
    }

    response = requests.get(
        endpoint,
        params=params,
        headers=REQUEST_HEADERS,
        timeout=20,
    )

    if response.status_code == 429:
        raise RuntimeError(
            "GDELT is temporarily limiting requests. Google News RSS will continue working."
        )

    response.raise_for_status()
    payload = response.json()
    records = []

    for article in payload.get("articles", []):
        records.append(
            {
                "title": clean_text(article.get("title", "")),
                "description": clean_text(article.get("seendate", "")),
                "url": article.get("url", ""),
                "source": clean_text(article.get("domain", "Unknown source")),
                "published": article.get("seendate", ""),
                "provider": "GDELT",
            }
        )

    return records


def group_similar_articles(records, similarity_threshold=0.74):
    groups = []

    for record in records:
        matched_group = None

        for group in groups:
            if title_similarity(record["title"], group[0]["title"]) >= similarity_threshold:
                matched_group = group
                break

        if matched_group is None:
            groups.append([record])
        else:
            matched_group.append(record)

    return groups


def build_intelligence_dataframe(records, query):
    if not records:
        return pd.DataFrame()

    query_terms = extract_query_terms(query)
    intelligence_rows = []

    for group in group_similar_articles(records):
        representative = max(
            group,
            key=lambda item: source_quality_score(item["source"]),
        )

        title = representative["title"]
        description = representative["description"]
        event_type = classify_event(title, description)
        content_type = classify_content_type(title, description)
        source_count = len({article["source"] for article in group})
        duplicate_count = len(group)

        relevance = calculate_relevance(title, description, query_terms)
        materiality = materiality_score(title, description, event_type)
        quality = source_quality_score(representative["source"])
        novelty = novelty_score(representative["published"], duplicate_count)
        confirmation = confirmation_score(source_count)
        evidence = evidence_status(content_type, source_count, quality)
        priority = priority_score(
            relevance,
            materiality,
            quality,
            novelty,
            confirmation,
            content_type,
        )
        confidence = confidence_percentage(relevance, quality, confirmation)

        intelligence_rows.append(
            {
                "title": title,
                "description": description,
                "url": representative["url"],
                "source": representative["source"],
                "published": representative["published"],
                "provider": representative["provider"],
                "event_type": event_type,
                "content_type": content_type,
                "evidence_status": evidence,
                "relevance": relevance,
                "materiality": materiality,
                "source_quality": quality,
                "novelty": novelty,
                "confirmation": confirmation,
                "source_count": source_count,
                "duplicate_count": duplicate_count,
                "priority_score": priority,
                "priority_label": priority_label(priority),
                "confidence": confidence,
                "why_it_matters": WHY_IT_MATTERS[event_type],
                "research_action": research_action(priority, event_type, evidence),
            }
        )

    dataframe = pd.DataFrame(intelligence_rows)
    dataframe["published_sort"] = pd.to_datetime(
        dataframe["published"],
        errors="coerce",
        utc=True,
    )

    return dataframe.sort_values(
        by=["priority_score", "materiality", "published_sort"],
        ascending=[False, False, False],
        na_position="last",
    )


with st.sidebar:
    st.header("Intelligence Controls")

    topic = st.selectbox(
        "Research topic",
        list(TOPIC_PRESETS.keys()),
    )

    search_query = st.text_area(
        "Companies, industries, or keywords",
        value=TOPIC_PRESETS[topic],
        height=100,
        placeholder='Example: Nvidia OR AMD OR TSMC OR "export controls"',
    )

    region = st.selectbox(
        "Geographic focus",
        list(REGION_TERMS.keys()),
    )

    selected_sources = st.multiselect(
        "News sources",
        ["Google News RSS", "GDELT"],
        default=["Google News RSS"],
        help="Google News RSS is the stable default. GDELT may temporarily limit requests.",
    )

    minimum_priority = st.slider(
        "Minimum priority score",
        min_value=1.0,
        max_value=10.0,
        value=1.0,
        step=0.5,
    )

    minimum_relevance = st.slider(
        "Minimum relevance",
        min_value=1,
        max_value=10,
        value=1,
    )

    refresh_button = st.button(
        "🔄 Refresh Intelligence",
        width="stretch",
    )


if refresh_button:
    fetch_google_news.clear()
    fetch_gdelt.clear()

search_query = search_query.strip()

if not search_query:
    st.warning("Enter at least one company, industry, country, or topic.")
    st.stop()

region_term = REGION_TERMS[region]
final_query = (
    f"({search_query}) AND ({region_term})"
    if region_term
    else search_query
)

records = []
source_errors = []

with st.spinner("Collecting and analyzing financial news..."):
    if "Google News RSS" in selected_sources:
        try:
            records.extend(fetch_google_news(final_query))
        except Exception as error:
            source_errors.append(f"Google News RSS error: {error}")

    if "GDELT" in selected_sources:
        try:
            records.extend(fetch_gdelt(final_query))
        except Exception as error:
            source_errors.append(f"GDELT: {error}")

for error_message in source_errors:
    st.warning(error_message)

intelligence = build_intelligence_dataframe(records, search_query)

if intelligence.empty:
    st.info("No stories were returned. Try fewer keywords or select Worldwide.")
    st.stop()

intelligence = intelligence[
    (intelligence["priority_score"] >= minimum_priority)
    & (intelligence["relevance"] >= minimum_relevance)
]

metric_one, metric_two, metric_three, metric_four = st.columns(4)

metric_one.metric("Unique developments", len(intelligence))
metric_two.metric(
    "High-priority stories",
    int((intelligence["priority_score"] >= 7).sum()),
)
metric_three.metric(
    "Confirmed by 2+ sources",
    int((intelligence["source_count"] >= 2).sum()),
)
metric_four.metric(
    "Average priority",
    f"{intelligence['priority_score'].mean():.1f}/10" if not intelligence.empty else "0/10",
)

feed_tab, summary_tab, priorities_tab, data_tab = st.tabs(
    [
        "Intelligence Feed",
        "Score Summary",
        "Research Priorities",
        "Data",
    ]
)

with feed_tab:
    for _, article in intelligence.iterrows():
        with st.container(border=True):
            title_column, priority_column = st.columns([5, 1])

            with title_column:
                st.subheader(article["title"])

            with priority_column:
                st.metric("Priority", f'{article["priority_score"]}/10')

            st.caption(
                f'{article["source"]} • {article["published"]} • {article["provider"]}'
            )

            st.write(f'**Classification:** {article["event_type"]}')
            st.write(f'**Content type:** {article["content_type"]}')
            st.write(f'**Evidence status:** {article["evidence_status"]}')
            st.write(f'**Priority level:** {article["priority_label"]}')

            score_one, score_two, score_three = st.columns(3)
            score_one.metric("Relevance", f'{article["relevance"]}/10')
            score_two.metric("Materiality", f'{article["materiality"]}/10')
            score_three.metric("Source quality", f'{article["source_quality"]}/10')

            score_four, score_five, score_six = st.columns(3)
            score_four.metric("Novelty", f'{article["novelty"]}/10')
            score_five.metric("Confirmation", f'{article["confirmation"]}/10')
            score_six.metric("Confidence", f'{article["confidence"]}%')

            if article["duplicate_count"] > 1:
                st.info(
                    f'{article["duplicate_count"]} similar versions were grouped into one development.'
                )

            if article["source_count"] > 1:
                st.success(
                    f'Confirmed across {article["source_count"]} different sources.'
                )

            st.markdown("#### Why it may matter")
            st.write(article["why_it_matters"])

            st.markdown("#### Recommended research action")
            st.write(article["research_action"])

            if article["url"]:
                st.link_button("Open original report", article["url"])

with summary_tab:
    event_summary = (
        intelligence
        .groupby("event_type", as_index=False)
        .agg(
            stories=("title", "count"),
            average_priority=("priority_score", "mean"),
            average_relevance=("relevance", "mean"),
            average_materiality=("materiality", "mean"),
        )
        .sort_values(
            by=["average_priority", "stories"],
            ascending=[False, False],
        )
    )

    for column in [
        "average_priority",
        "average_relevance",
        "average_materiality",
    ]:
        event_summary[column] = event_summary[column].round(1)

    st.dataframe(
        event_summary,
        width="stretch",
        hide_index=True,
    )

with priorities_tab:
    st.markdown("### Highest-priority developments")

    for number, (_, article) in enumerate(
        intelligence.head(10).iterrows(),
        start=1,
    ):
        st.markdown(f"### {number}. {article['title']}")
        st.write(f"**Classification:** {article['event_type']}")
        st.write(f"**Content type:** {article['content_type']}")
        st.write(f"**Evidence:** {article['evidence_status']}")
        st.write(
            f"**Priority:** {article['priority_score']}/10 "
            f"({article['priority_label']})"
        )
        st.write(f"**Relevance:** {article['relevance']}/10")
        st.write(f"**Materiality:** {article['materiality']}/10")
        st.write(f"**Research action:** {article['research_action']}")
        st.markdown("---")

with data_tab:
    display_columns = [
        "published",
        "title",
        "source",
        "event_type",
        "content_type",
        "evidence_status",
        "priority_score",
        "priority_label",
        "relevance",
        "materiality",
        "source_quality",
        "novelty",
        "confirmation",
        "confidence",
        "source_count",
        "provider",
        "url",
    ]

    st.dataframe(
        intelligence[display_columns],
        width="stretch",
        hide_index=True,
    )

    csv_data = (
        intelligence[display_columns]
        .to_csv(index=False)
        .encode("utf-8")
    )

    st.download_button(
        "Download intelligence report as CSV",
        data=csv_data,
        file_name="ardy_financial_intelligence_v3_1.csv",
        mime="text/csv",
    )

st.caption(
    "This platform is a research instrument, not financial advice. "
    "Verify scores using original reporting, company filings, earnings calls, "
    "and official economic data."
)