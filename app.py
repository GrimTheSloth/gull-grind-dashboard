"""Gull & Grind sales dashboard."""
import pandas as pd
import streamlit as st
import model

st.set_page_config(page_title="Gull & Grind Sales", page_icon="☕", layout="wide")
MEASURES = {"Total sales ($)": "total_sales", "Customers": "customers",
            "Coffee sales ($)": "coffee_sales", "Ice-cream sales ($)": "ice_cream_sales",
            "Food sales ($)": "food_sales"}
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

@st.cache_data
def get_data():
    sales, stores, plan = model.load()
    sales["Store"] = sales.store_name
    return sales, stores, plan

@st.cache_resource
def get_models():
    return model.fit(get_data()[0])

def chart(kind, title, data, x_label, y_label, how_to_read, **options):
    """Titled, labelled chart with a one-sentence reading guide."""
    st.subheader(title)
    kind(data, x_label=x_label, y_label=y_label, **options)
    st.caption(how_to_read)

def totals(df):
    """Headline figures, using only open days with recorded sales."""
    df = df[(df.open == 1) & df.total_sales.notna() & df.customers.notna()]
    if df.empty:
        return None
    sales, people = df.total_sales.sum(), df.customers.sum()
    return {"Total sales": sales, "Customers": people,
            "Sales per customer": sales / people,
            "Customers per staff hour": people / df.staff_hours.sum()}

def overview(now, before, stores):
    current, last = totals(now), totals(before)
    for col, name in zip(st.columns(4), current):
        money = "$" if "ales" in name else ""
        digits = 2 if "per" in name else 0
        change = f"{current[name] / last[name] - 1:+.1%} vs a year earlier" if last else None
        col.metric(name, f"{money}{current[name]:,.{digits}f}", change)
    st.caption("Each figure covers the chosen stores and dates, compared with the same dates a year "
               "earlier. A newly opened store raises totals. No comparison is shown before 2023.")
    table = []
    for name, rows in now.groupby("Store"):
        cur, old = totals(rows), totals(before[before.Store == name])
        if cur:
            table.append({"Store": name, **{k: round(v, 2) for k, v in cur.items()},
                          "Sales change (%)": round((cur["Total sales"] / old["Total sales"] - 1) * 100, 1) if old else None})
    st.subheader("Store by store (sales in $)")
    st.dataframe(pd.DataFrame(table), hide_index=True)
    st.subheader("Where the stores are")
    st.map(stores[stores.store_name.isin(now.Store)], latitude="latitude", longitude="longitude", size=200)
    st.caption("Each dot is one of the chosen stores.")

def trends(now, col, label):
    step = st.radio("Show totals by", ["Day", "Week", "Month"], index=1, horizontal=True)
    rule = {"Day": "D", "Week": "W", "Month": "MS"}[step]
    table = now.pivot_table(index="date", columns="Store", values=col).resample(rule).sum(min_count=1)
    chart(st.line_chart, f"{label} by {step.lower()}", table, "Date", label,
          "Each line is a store; gaps mean closed, and the first and last periods may be partial.")

def patterns(opened, col, label):
    views = {"Day of week": "weekday", "Month": "month", "Holiday": "holiday",
             "Festival": "event", "Brock calendar": "brock_session"}
    choice = st.selectbox("Compare by", list(views))
    key = views[choice]
    data = model.features(opened)
    table = data.pivot_table(index=key, columns="Store", values=col)
    if key == "weekday":
        table.index = [DAYS[i] for i in table.index]
    elif key == "month":
        table.index = [MONTHS[i - 1] for i in table.index]
    else:
        table = table.rename(index={"None": "Ordinary day", "classes": "Classes", "exams": "Exams",
                                    "break": "Break", "reading_week": "Reading week",
                                    "summer_session": "Summer session"})
    chart(st.bar_chart, f"Average open day by {choice.lower()}", table, choice, label,
          "Taller bars mean a busier average open day; rare holidays rest on only a few days.",
          stack=False, sort=False)

def weather(opened, col, label):
    low, high = st.slider("Daily high (°C)", -20, 40, (-20, 40))
    data = opened[opened.temp.between(low, high)].rename(columns={"temp": "High", col: "Value"})
    chart(st.scatter_chart, f"{label} and temperature", data, "Daily high (°C)", label,
          "Each dot is one open day; an upward slope means warmer days bring more.",
          x="High", y="Value", color="Store")
    data = data.assign(Day=data.rain.map({1.0: "Rain or snow", 0.0: "Dry"}))
    table = data.pivot_table(index="Day", columns="Store", values="Value")
    chart(st.bar_chart, "Rain or snow compared with dry days", table, "Type of day", label,
          "Compare each store’s two bars; season also affects this gap.", stack=False)

def efficiency(opened):
    data = opened.dropna(subset=["total_sales", "customers"])
    months = data.groupby([pd.Grouper(key="date", freq="MS"), "Store"])[["total_sales", "customers", "staff_hours"]].sum()
    for title, top, bottom, unit in [("Sales per customer", "total_sales", "customers", "Dollars per customer"),
                                     ("Customers per staff hour", "customers", "staff_hours", "Customers per hour")]:
        chart(st.line_chart, title, (months[top] / months[bottom]).unstack(), "Month", unit,
              "Each point is one month; higher means more from each customer or staff hour.")
    st.subheader("Do promotion days pay off?")
    rows = []
    for name, store in data.groupby("Store"):
        means = store.groupby([store.date.dt.dayofweek, "promo"])[["total_sales", "customers", "coffee_sales"]].mean().unstack()
        if (store.promo == 1).any():
            weights = store[store.promo == 1].date.dt.dayofweek.value_counts()
            row = {"Store": name, "Promotion days": int(weights.sum())}
            for col, text in [("total_sales", "Total sales"), ("customers", "Customers"), ("coffee_sales", "Coffee sales")]:
                gap = (means[col][1] / means[col][0] - 1).dropna()
                row[f"{text} change (%)"] = round((gap * weights[gap.index]).sum() / weights[gap.index].sum() * 100, 1)
            rows.append(row)
    st.dataframe(pd.DataFrame(rows), hide_index=True)
    st.caption("Promotion days against ordinary days on the same weekday at the same store. "
               "Season and weather are not held equal, and this is sales, not profit.")

def outlook(chosen):
    sales, _, plan = get_data()
    models = get_models()
    st.subheader("What if?")
    warmer = st.slider("Summer (June to August) warmer or cooler than usual (°C)", -5.0, 5.0, 0.0, 0.5)
    rainy = st.slider("Share of summer days with rain (%)", 0, 100, 40) if st.checkbox("Set summer rain") else None
    extra = st.slider("Extra growth or decline on top of the plan (%)", -10, 10, 0)
    result = model.forecast(models, sales, plan, warmer, None if rainy is None else rainy / 100, 1 + extra / 100)
    ids = sales[sales.Store.isin(chosen)].store_id.unique()
    result = result[result.store_id.isin(ids)]
    past = sales[(sales.date.dt.year == 2025) & sales.store_id.isin(ids)]
    step = st.radio("Show by", ["Month", "Week"], horizontal=True)
    rule = "MS" if step == "Month" else "W"
    both = pd.concat({"2025 actual": past.groupby("date").total_sales.sum(),
                      "2026 forecast": result.groupby("date").forecast_total_sales.sum()}, axis=1)
    both = both.resample(rule).sum(min_count=1)
    st.metric("2026 forecast, chosen stores", f"${result.forecast_total_sales.sum():,.0f}")
    chart(st.line_chart, f"Sales by {step.lower()}: 2025 actual and 2026 forecast", both, "Date", "Sales ($)",
          "The left line is what happened and the right line is what to expect; end weeks may be partial.")
    names = dict(zip(sales.store_id, sales.Store))
    table = result.assign(Store=result.store_id.map(names)).pivot_table(
        index="date", columns="Store", values="forecast_total_sales", aggfunc="sum").resample(rule).sum()
    st.subheader(f"Forecast by store and {step.lower()} ($)")
    st.dataframe(table.round(0).rename(index=lambda d: d.strftime("%Y-%m-%d")))
    st.subheader("How well does the model fit?")
    st.dataframe(pd.DataFrame([{"Store": names[s], "R-squared": round(m.rsquared, 2)} for s, m in models.items() if s in ids]), hide_index=True)
    st.caption("R-squared is the share of day-to-day ups and downs (in percentage terms) that the model "
               "explains on past data: 1 is perfect. It does not guarantee the same accuracy for 2026.")
    st.info("The 3% price increase is added once, to forecasts from April 1, 2026. The model’s starting "
            "level comes from recent sales at current prices, so the increase is not already in it.")

def about(sales):
    st.subheader("About the data")
    missing = sales[sales[["total_sales", "temp_high_c"]].isna().any(axis=1)]
    st.write(f"The data are simulated daily records for 2022–2025 ({len(sales):,} store-days). "
             f"{(sales.open == 0).sum():,} store-days were closed. They are left out of averages.")
    st.write(f"{sales.total_sales.isna().sum()} store-days are missing sales and customers. These are left out, "
             f"not counted as zero. {sales[sales.temp_high_c.isna()].date.nunique()} dates are missing the temperature, "
             "which is estimated from the days on either side.")
    table = missing[["date", "Store", "total_sales", "temp_high_c"]]
    table.columns = ["Date", "Store", "Total sales ($)", "Daily high (°C)"]
    st.dataframe(table.assign(Date=table.Date.dt.date), hide_index=True)

sales, stores, _ = get_data()
st.title("Gull & Grind sales")
page = st.sidebar.radio("Page", ["Overview", "Trends", "Patterns", "Weather", "Efficiency", "2026 forecast", "About the data"])
names = list(stores.store_name)
chosen = st.sidebar.multiselect("Stores", names, default=names)
first, last = sales.date.min().date(), sales.date.max().date()
dates = st.sidebar.date_input("History dates", (pd.Timestamp("2025-01-01").date(), last), first, last)
label = st.sidebar.selectbox("Measure", list(MEASURES))
col = MEASURES[label]
if not chosen or len(dates) != 2:
    st.warning("Choose at least one store, and both a start and an end date.")
    st.stop()
start, end = map(pd.Timestamp, dates)
mine = sales[sales.Store.isin(chosen)]
now = mine[mine.date.between(start, end)]
year = pd.DateOffset(years=1)
before = mine[mine.date.between(start - year, end - year)] if start - year >= sales.date.min() else mine.iloc[0:0]
opened = now[now.open == 1]

if page == "2026 forecast":
    st.caption("The forecast follows your store choice; the history dates and measure do not change it.")
    outlook(chosen)
elif page == "About the data":
    about(sales)
elif opened.empty:
    st.warning("The chosen stores were closed for all these dates. Try a wider date range.")
elif page == "Overview":
    overview(now, before, stores)
elif page == "Trends":
    trends(now[now.open == 1], col, label)
elif page == "Patterns":
    patterns(opened, col, label)
elif page == "Weather":
    weather(opened, col, label)
else:
    st.caption("This page follows your stores and dates; its measures are fixed.")
    efficiency(opened)
