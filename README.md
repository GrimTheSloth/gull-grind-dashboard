# Gull & Grind Sales Dashboard

## What the app does
Explore daily sales from 2022 to 2025 for Gull & Grind’s five shops, then forecast total sales for each store and day in 2026.

## How to use each page
Use the sidebar to select stores, date ranges, and measures.

- Overview: key figures compared with the previous year, plus a store table and map.
- Trends: daily, weekly, or monthly sales totals by store.
- Patterns: average sales on open days, grouped by weekday, month, holiday, festival, or Brock calendar day.
- Weather: how temperature relates to the selected measure, and how rainy or snowy days compare with dry days.
- Efficiency: sales per customer, customers per staff hour, and promotion days compared with the same weekday.
- 2026 forecast: 2025 and 2026 side by side, with a table, weather and growth scenarios, and model-fit details.
- About the data: how closed days and missing values are handled.

## Forecast method and model fit
Each store has its own regression model based on the logarithm of daily sales. The model includes month, weekday, holiday, festival, Brock session, promotion, temperature and its square, plus rain or snow. Yearly levels allow the 2026 forecast to begin from the most recent level. Downtown has a separate level from September 2024, when foot traffic declined. Niagara Falls instead uses an opening ramp during its first year.

The 2026 forecast uses typical weather for each date. Assumed volume growth is 0% for Downtown, 1% for Port Dalhousie, 3% for Niagara-on-the-Lake, 4% for Brock, and 2% for Niagara Falls. A 3% price increase is applied once from April 1.

R-squared values for log sales are 0.81 for Downtown, 0.93 for Port Dalhousie, 0.93 for Niagara-on-the-Lake, 0.95 for Brock, and 0.96 for Niagara Falls.

As a check, models trained on 2022 to 2024 data were used to predict 2025 sales for the four older stores. Their average weekly error was about 7% without added growth and about 5 to 6% with 3 to 5% growth. This test used actual 2025 weather and settings selected after comparing results, so the 2026 forecast may be less accurate.

## Closed days and missing values
Closed days are excluded from averages and forecast as zero. Missing sales and customer data are excluded rather than treated as zero. Missing temperatures are estimated using values from neighbouring days.

## AI-use statement
I used Claude (Claude Sonnet 5.6, via claude.ai) to analyse the data, select and backtest the forecasting method. In addition to that, it was used to aid in writing and testing the code, as well as drafting this README.

# NOTE
When trying to run it, in the terminal run:

pip install -r requirements.txt

streamlit run app.py

Then open port 8501 from the ports tab.

If you get "streamlit: command not found", use "python -m streamlit run app.py"