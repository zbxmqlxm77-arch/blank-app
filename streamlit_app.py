"""Interactive macro dashboard powered by Yahoo Finance and Google News."""

from __future__ import annotations

import base64
import io
from datetime import datetime

import matplotlib.pyplot as plt
import pandas as pd
import pytz
import streamlit as st
import yfinance as yf
from feedparser import parse


st.set_page_config(page_title="윌리엄의 Macro Insight", page_icon="📊", layout="wide")


def create_sparkline(data_series: pd.Series, color: str) -> str:
    """Return a base64-encoded sparkline image for the given series."""
    plt.figure(figsize=(2, 0.5))
    plt.plot(data_series.index, data_series.values, color=color, linewidth=2)
    plt.axis("off")
    plt.fill_between(
        data_series.index, data_series.values, data_series.min(), color=color, alpha=0.1
    )

    image = io.BytesIO()
    plt.savefig(image, format="png", transparent=True, bbox_inches="tight", pad_inches=0)
    image.seek(0)
    plt.close()
    return base64.b64encode(image.getvalue()).decode()


@st.cache_data(show_spinner="🕵️‍♂️ 윌리엄이 데이터를 수집하는 중...")
def get_market_data() -> tuple[pd.DataFrame, pd.DataFrame]:
    tickers = {
        "비트코인 (BTC/KRW)": "BTC-KRW",
        "이더리움 (ETH/KRW)": "ETH-KRW",
        "달러 지수 (DXY)": "DX-Y.NYB",
        "달러/원 (USD/KRW)": "KRW=X",
        "엔/원 (JPY/KRW)": "JPYKRW=X",
        "위안/원 (CNY/KRW)": "CNYKRW=X",
        "유로/원 (EUR/KRW)": "EURKRW=X",
        "나스닥 종합": "^IXIC",
        "S&P 500": "^GSPC",
        "다우존스": "^DJI",
        "니케이 225": "^N225",
        "상해종합": "000001.SS",
        "코스피": "^KS11",
        "WTI 원유": "CL=F",
        "국제 금": "GC=F",
        "미국 국채 10년": "^TNX",
        "미국 국채 2년": "^FVX",
    }

    display_rows: list[dict[str, str]] = []
    excel_rows: list[dict[str, str | float]] = []

    now_str = datetime.now(pytz.timezone("Asia/Seoul")).strftime("%Y-%m-%d %H:%M:%S")

    for name, ticker in tickers.items():
        try:
            stock = yf.Ticker(ticker)
            history = stock.history(period="1mo")

            if history.empty:
                continue

            close_prices = history["Close"].dropna()
            if close_prices.empty:
                continue

            current_price = close_prices.iloc[-1]

            if len(close_prices) > 1:
                prev_close = close_prices.iloc[-2]
                change_pct = ((current_price - prev_close) / prev_close) * 100
                change_val = current_price - prev_close
            else:
                change_pct = 0.0
                change_val = 0.0

            excel_rows.append(
                {
                    "수집 시간": now_str,
                    "지표명": name,
                    "티커": ticker,
                    "현재가": current_price,
                    "전일 대비": change_val,
                    "등락률(%)": round(change_pct, 2),
                }
            )

            if change_pct > 0:
                emoji = "🔴"
                color = "#ff4d4d"
                sign = "+"
                trend_color = "red"
            elif change_pct < 0:
                emoji = "🔵"
                color = "#4d79ff"
                sign = ""
                trend_color = "blue"
            else:
                emoji = "⚪️"
                color = "gray"
                sign = ""
                trend_color = "gray"

            if "KRW" in name or "코스피" in name or "니케이" in name:
                price_str = f"{current_price:,.0f}"
            else:
                price_str = f"{current_price:,.2f}"

            sparkline_base64 = create_sparkline(close_prices, trend_color)

            display_rows.append(
                {
                    "지표 (Index)": name,
                    "가격 (Price)": price_str,
                    "변동 (Change)": f"{emoji} {sign}{change_pct:.2f}% ({change_val:+.2f})",
                    "출처 (Source)": "Yahoo Finance",
                    "추세 (30D)": f"data:image/png;base64,{sparkline_base64}",
                    "컬러": color,
                }
            )
        except Exception:
            continue

    display_df = pd.DataFrame(display_rows)
    excel_df = pd.DataFrame(excel_rows)
    return display_df, excel_df


@st.cache_data(show_spinner="📰 오늘의 뉴스를 불러오는 중...")
def get_today_news() -> dict[str, list[dict[str, str]]]:
    rss_url = (
        "https://news.google.com/rss/search?q=경제+주식+금융+기업+부동산+when:1d&hl=ko&gl=KR&ceid=KR:ko"
    )
    feed = parse(rss_url)

    categories: dict[str, list[str]] = {
        "📆 일정": ["일정", "발표", "회의", "공모", "상장", "예정"],
        "🥔 핫이슈": ["트럼프", "속보", "단독", "최초", "전쟁", "대통령", "위기"],
        "📊 증시 UP&DOWN": ["코스피", "나스닥", "급등", "하락", "상한가", "마감", "폭락"],
        "✨ 금융시장 동향": ["금리", "환율", "국채", "달러", "보험", "은행", "대출"],
        "🍯 투자·재테크": ["ETF", "비트코인", "코인", "청약", "배당", "개미", "수익률"],
        "👂 산업 뉴스": ["수출", "수입", "반도체", "자동차", "조선", "바이오", "배터리"],
        "💼 기업 소식": ["삼성", "현대", "SK", "LG", "인수", "실적", "영업이익"],
        "⚙️ 테크(Tech)": ["AI", "인공지능", "테슬라", "애플", "기술", "플랫폼", "로봇"],
        "🗞️ 경제 정책": ["정부", "금융위", "금감원", "규제", "세금", "지원", "정책"],
        "🚩 경제 지표": ["물가", "CPI", "GDP", "고용", "인구", "지수"],
        "🏘️ 부동산": ["아파트", "분양", "청약", "전세", "매매", "재건축", "집값"],
    }

    news_data: dict[str, list[dict[str, str]]] = {key: [] for key in categories}

    for entry in feed.entries:
        title = entry.title
        link = entry.link
        matched = False

        for category, keywords in categories.items():
            if any(keyword in title for keyword in keywords):
                if len(news_data[category]) < 2:
                    news_data[category].append({"title": title, "link": link})
                    matched = True
                    break

        if not matched and len(news_data["🥔 핫이슈"]) < 3:
            news_data["🥔 핫이슈"].append({"title": title, "link": link})

    return news_data

def render_market_table(df: pd.DataFrame) -> None:
    if df.empty:
        st.info("데이터를 불러오지 못했습니다. 잠시 후 다시 시도해 주세요.")
        return

    table_style = """
        <style>
            .market-table {width: 100%; border-collapse: collapse; margin-top: 8px;}
            .market-table th {background: #f4f6f8; padding: 10px; text-align: center; border-bottom: 2px solid #e9ecef;}
            .market-table td {padding: 10px; border-bottom: 1px solid #f1f3f5;}
            .market-table tr:hover td {background: #f8f9fa;}
            .market-table .right {text-align: right;}
            .market-table .center {text-align: center;}
        </style>
    """

    rows_html = ""
    for _, row in df.iterrows():
        rows_html += "<tr>"
        rows_html += f"<td><b>{row['지표 (Index)']}</b></td>"
        rows_html += f"<td class='right'><b>{row['가격 (Price)']}</b></td>"
        rows_html += (
            f"<td class='center'><span style='color:{row['컬러']}'><b>{row['변동 (Change)']}</b></span></td>"
        )
        rows_html += f"<td class='center'>{row['출처 (Source)']}</td>"
        rows_html += (
            f"<td class='center'><img src='{row['추세 (30D)']}' alt='trend' width='120'/></td>"
        )
        rows_html += "</tr>"

    table_html = f"""
        {table_style}
        <table class='market-table'>
            <thead>
                <tr>
                    <th>지표 (Index)</th>
                    <th>가격 (Price)</th>
                    <th>변동 (Change)</th>
                    <th>출처 (Source)</th>
                    <th>추세 (30D)</th>
                </tr>
            </thead>
            <tbody>
                {rows_html}
            </tbody>
        </table>
    """

    st.markdown(table_html, unsafe_allow_html=True)


def to_excel_bytes(df: pd.DataFrame) -> bytes:
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        df.to_excel(writer, index=False)
    buffer.seek(0)
    return buffer.getvalue()


st.title("📊 윌리엄의 Macro Insight")
st.caption("오늘의 주요 시장 지표와 경제 뉴스를 한눈에 확인하세요.")

# Data section
with st.container():
    display_df, excel_df = get_market_data()

    st.subheader("1. 핵심 지표 라이브 (Live Ticker)")
    st.write("실시간 시장 가격과 추세를 확인하세요.")

    render_market_table(display_df)

# News section
with st.container():
    st.subheader("2. 오늘의 경제뉴스 브리핑")
    news_data = get_today_news()

    if news_data:
        columns = st.columns(2)
        for idx, (category, items) in enumerate(news_data.items()):
            with columns[idx % 2]:
                st.markdown(f"#### {category}")
                if items:
                    for item in items:
                        st.markdown(f"▪ [ {item['title']} ]({item['link']})")
                else:
                    st.markdown("<span style='color:#999'>(관련 주요 뉴스가 아직 없어요)</span>", unsafe_allow_html=True)

# Download section
with st.container():
    st.subheader("3. 데이터 다운로드")

    if not excel_df.empty:
        excel_bytes = to_excel_bytes(excel_df)
        file_name = f"Williams_Data_{datetime.now().strftime('%Y%m%d')}.xlsx"
        st.download_button(
            "💾 Excel 저장",
            data=excel_bytes,
            file_name=file_name,
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
    else:
        st.caption("다운로드할 데이터가 준비되지 않았습니다.")

st.divider()
st.caption("Data Powered by Yahoo Finance & Google News | 윌리엄의 Macro Insight")
