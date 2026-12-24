import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="Kathmandu Air Quality", layout="wide")

DATA_DIR = Path(__file__).resolve().parent / "published"

WHO_LIMIT = 15
NEPAL_LIMIT = 40
GREEN, YELLOW, RED = "#16a34a", "#eab308", "#dc2626"
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
SEASONS = {
    12: "Winter", 1: "Winter", 2: "Winter",
    3: "Pre-monsoon", 4: "Pre-monsoon", 5: "Pre-monsoon",
    6: "Monsoon", 7: "Monsoon", 8: "Monsoon", 9: "Monsoon",
    10: "Post-monsoon", 11: "Post-monsoon",
}
SEASON_ORDER = ["Winter", "Pre-monsoon", "Monsoon", "Post-monsoon"]

@st.cache_data(ttl=300)
def load(name: str) -> pd.DataFrame:
    """Read one exported file (see scripts/export_data.py)."""
    return pd.read_csv(DATA_DIR / f"{name}.csv")


def category(value: float) -> tuple[str, str]:
    if value <= WHO_LIMIT:
        return "within the WHO guideline", GREEN
    if value <= NEPAL_LIMIT:
        return "within Nepal's standard", "#a16207"
    return "above Nepal's standard", RED


def style(fig: go.Figure, height: int = 320) -> go.Figure:
    fig.update_layout(height=height, margin=dict(l=0, r=0, t=10, b=0))
    return fig


def add_limits(fig: go.Figure) -> None:
    fig.add_hline(y=WHO_LIMIT, line_dash="dash", line_color=GREEN, annotation_text="WHO 15")
    fig.add_hline(y=NEPAL_LIMIT, line_dash="dash", line_color=RED, annotation_text="Nepal 40")


daily = load("daily")
if daily.empty:
    st.warning("No data found. Run scripts/export_data.py first.")
    st.stop()
daily["observed_date"] = pd.to_datetime(daily["observed_date"])
daily["year"] = daily["observed_date"].dt.year
daily["month"] = daily["observed_date"].dt.month
daily["above"] = daily["avg_pm2_5"] > NEPAL_LIMIT

latest = daily.iloc[-1]
latest_day = latest["observed_date"]
label, color = category(latest["avg_pm2_5"])

# ── Headline ──────────────────────────────────────────────────────────────────
st.title("Kathmandu Air Quality")
st.markdown(
    f"### On {latest_day:%d %B %Y} the air was "
    f"<span style='color:{color}'>{label}</span>: "
    f"{latest['avg_pm2_5'] / WHO_LIMIT:.1f} times the WHO daily guideline.",
    unsafe_allow_html=True,
)
st.caption(
    "Model estimates from [Open-Meteo](https://open-meteo.com/) (CAMS), "
    "not sensor readings in Kathmandu."
)

last_30 = daily.tail(30)
this_month = daily[(daily["year"] == latest_day.year) & (daily["month"] == latest_day.month)]
# Compare the same days of the month, so a part-month is not set against a full one.
last_year = daily[
    (daily["year"] == latest_day.year - 1)
    & (daily["month"] == latest_day.month)
    & (daily["observed_date"].dt.day <= latest_day.day)
]

a, b, c, d = st.columns(4)
a.metric("Daily average PM2.5", f"{latest['avg_pm2_5']:.1f} µg/m³", border=True)
b.metric("Worst hour that day", f"{latest['max_pm2_5']:.1f} µg/m³", border=True)
c.metric("Days above 40, last 30", f"{int(last_30['above'].sum())} of {len(last_30)}", border=True)
d.metric(
    f"{latest_day:%B} so far",
    f"{this_month['avg_pm2_5'].mean():.1f} µg/m³",
    delta=(
        f"{this_month['avg_pm2_5'].mean() - last_year['avg_pm2_5'].mean():+.1f} vs same days last year"
        if not last_year.empty
        else None
    ),
    delta_color="inverse",
    border=True,
)

# ── Forecast ──────────────────────────────────────────────────────────────────
forecast_file = DATA_DIR / "forecast.json"
if forecast_file.exists():
    f = json.loads(forecast_file.read_text(encoding="utf-8"))
    model_mae, base_mae = f["model_scores"]["mae"], f["baseline_scores"]["mae"]
    st.subheader("Next-day forecast")
    left, right = st.columns([1, 2])
    left.metric(
        f"PM2.5 for {pd.to_datetime(f['forecast_for']):%d %B %Y}",
        f"{f['forecast_pm2_5']:.1f} µg/m³",
        border=True,
    )
    right.markdown(
        f"Made from data up to **{pd.to_datetime(f['data_up_to']):%d %B}**. "
        f"Tested on {f['test_days']} recent days, the model was off by **{model_mae}** µg/m³ on average, "
        f"against **{base_mae}** for simply saying \"same as the day before\".\n\n"
        f"It picked the right side of Nepal's limit on {f['model_scores']['limit_accuracy']}% of days, "
        f"against {f['baseline_scores']['limit_accuracy']}% for the simple rule."
    )

# ── Calendar ──────────────────────────────────────────────────────────────────
st.subheader("Every day, coloured by limit")
years = sorted(daily["year"].unique(), reverse=True)
year = st.radio("Year", years, horizontal=True)
grid = daily[daily["year"] == year].assign(day=lambda x: x["observed_date"].dt.day)
values = grid.pivot(index="month", columns="day", values="avg_pm2_5").reindex(
    index=range(1, 13), columns=range(1, 32)
)
# Three flat colour bands: 0 = within WHO, 1 = within Nepal, 2 = above Nepal.
bands = values.apply(
    lambda col: col.map(lambda v: None if pd.isna(v) else (v > WHO_LIMIT) + (v > NEPAL_LIMIT))
).astype(float)
calendar_fig = go.Figure(
    go.Heatmap(
        z=bands.values,
        x=list(range(1, 32)),
        y=MONTHS,
        customdata=values.values,
        colorscale=[
            [0, GREEN], [1 / 3, GREEN], [1 / 3, YELLOW],
            [2 / 3, YELLOW], [2 / 3, RED], [1, RED],
        ],
        zmin=-0.5,
        zmax=2.5,
        showscale=False,
        xgap=2,
        ygap=2,
        hoverongaps=False,
        hovertemplate="%{x} %{y}: %{customdata:.1f} µg/m³<extra></extra>",
    )
)
calendar_fig.update_yaxes(autorange="reversed")
calendar_fig.update_xaxes(dtick=1)
st.plotly_chart(style(calendar_fig, 360), width="stretch")
st.caption("🟩 15 or less  🟨 15 to 40  🟥 above 40 (µg/m³, daily average). Blank means no data.")

left, right = st.columns(2)

# ── Time of day ───────────────────────────────────────────────────────────────
with left:
    st.subheader("Which hours are worst?")
    hourly = load("hourly_profile")
    hourly["season"] = hourly["month"].map(SEASONS)
    hourly["total"] = hourly["pm2_5"] * hourly["n"]
    profile = hourly.groupby(["season", "hour"], as_index=False)[["total", "n"]].sum()
    profile["pm2_5"] = profile["total"] / profile["n"]
    fig = px.line(
        profile,
        x="hour",
        y="pm2_5",
        color="season",
        category_orders={"season": SEASON_ORDER},
        labels={"hour": "Hour (Kathmandu time)", "pm2_5": "Average PM2.5 (µg/m³)", "season": ""},
    )
    fig.update_layout(legend=dict(orientation="h", y=1.12), hovermode="x unified")
    st.plotly_chart(style(fig), width="stretch")
    st.caption("Average over all years. The model smooths out street-level peaks.")

# ── Rain ──────────────────────────────────────────────────────────────────────
with right:
    st.subheader("Rainy days against dry days")
    rain = load("rain")
    rain["observed_date"] = pd.to_datetime(rain["observed_date"])
    merged = daily.merge(rain, on="observed_date")
    merged["season"] = merged["month"].map(SEASONS)
    merged["weather"] = (merged["rain_mm"] >= 1).map({True: "Rain (1 mm or more)", False: "Dry"})
    by_rain = merged.groupby(["season", "weather"], as_index=False).agg(
        pm2_5=("avg_pm2_5", "mean"), days=("avg_pm2_5", "size")
    )
    fig = px.bar(
        by_rain,
        x="season",
        y="pm2_5",
        color="weather",
        barmode="group",
        hover_data=["days"],
        category_orders={"season": SEASON_ORDER, "weather": ["Dry", "Rain (1 mm or more)"]},
        labels={"season": "", "pm2_5": "Average PM2.5 (µg/m³)", "weather": ""},
    )
    fig.update_layout(legend=dict(orientation="h", y=1.12))
    st.plotly_chart(style(fig), width="stretch")
    st.caption("Compared within each season. This shows a pattern, not proof that rain is the cause.")

# ── Trend ─────────────────────────────────────────────────────────────────────
st.subheader("Daily trend")
window = st.radio("Range", ["90 days", "1 year", "All"], horizontal=True)
plot_df = daily.tail({"90 days": 90, "1 year": 365, "All": len(daily)}[window])
fig = go.Figure(go.Scatter(x=plot_df["observed_date"], y=plot_df["avg_pm2_5"], mode="lines", name="PM2.5"))
add_limits(fig)
fig.update_layout(yaxis_title="PM2.5 (µg/m³)", hovermode="x unified")
st.plotly_chart(style(fig), width="stretch")

left, right = st.columns(2)

with left:
    st.subheader("Monthly average by year")
    monthly = daily.groupby(["year", "month"], as_index=False)["avg_pm2_5"].mean()
    monthly["year"] = monthly["year"].astype(str)
    fig = px.line(
        monthly, x="month", y="avg_pm2_5", color="year", markers=True,
        labels={"month": "", "avg_pm2_5": "Average PM2.5 (µg/m³)", "year": ""},
    )
    fig.update_xaxes(tickmode="array", tickvals=list(range(1, 13)), ticktext=MONTHS)
    fig.update_layout(legend=dict(orientation="h", y=1.12), hovermode="x unified")
    st.plotly_chart(style(fig), width="stretch")

with right:
    st.subheader("Share of days above 40")
    share = daily.groupby(["year", "month"])["above"].mean().mul(100).unstack("month")
    share = share.reindex(columns=range(1, 13))
    fig = go.Figure(
        go.Heatmap(
            z=share.values,
            x=MONTHS,
            y=share.index.astype(str),
            colorscale="Reds",
            zmin=0,
            zmax=100,
            xgap=2,
            ygap=2,
            texttemplate="%{z:.0f}",
            hoverongaps=False,
            hovertemplate="%{x} %{y}: %{z:.0f}% of days<extra></extra>",
            showscale=False,
        )
    )
    fig.update_yaxes(autorange="reversed", type="category")
    st.plotly_chart(style(fig), width="stretch")
    st.caption("Percent of days with a daily average above Nepal's standard. Some months are partial.")

with st.expander("Recent daily values"):
    st.dataframe(
        daily[["observed_date", "avg_pm2_5", "max_pm2_5", "avg_pm10"]].tail(30).iloc[::-1],
        width="stretch",
        hide_index=True,
    )
