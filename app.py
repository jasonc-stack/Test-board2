import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from datetime import datetime

# --- 页面配置 ---
st.set_page_config(page_title="US Market Sentinel", layout="wide", page_icon="📈")

# 自定义 CSS 让手机端显示更像 APP
st.markdown("""
    <style>
    .stApp {background-color: #0e1117;}
    .metric-card {background-color: #1f2937; padding: 15px; border-radius: 10px; border: 1px solid #374151; margin-bottom: 10px;}
    h1, h2, h3 {color: #e5e7eb;}
    p {color: #9ca3af;}
    </style>
    """, unsafe_allow_html=True)

# --- 核心标题区 ---
st.title("🛡️ US Market Sentinel")
st.caption(f"Last Updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

# --- 刷新按钮 ---
if st.button('🔄 刷新数据 (Refresh)', type="primary"):
    st.rerun()

# --- 数据获取函数 (带缓存) ---
@st.cache_data(ttl=300) # 5分钟缓存，防止频繁请求被封
def get_market_data():
    tickers = {
        "SP500": "^GSPC",
        "VIX": "^VIX",
        "10Y_Yield": "^TNX",
        "2Y_Yield": "^FVX", # 使用5年期作为近似或寻找更准确的2Y代码，Yahoo 2Y有时候不稳定，这里演示逻辑
        "Junk_Bond": "HYG",
        "Treasury_Bond": "IEI", 
        "Breadth_RSP": "RSP", # 等权重
        "Breadth_SPY": "SPY"  # 市值权重
    }
    
    data = yf.download(list(tickers.values()), period="1y", progress=False)['Close']
    
    # 清洗数据
    df = pd.DataFrame()
    for key, symbol in tickers.items():
        if symbol in data.columns:
            df[key] = data[symbol]
        else:
            # 处理多层索引问题
            try:
                df[key] = data.xs(symbol, level=1, axis=1)
            except:
                pass
            
    return df

# --- 加载数据 ---
try:
    with st.spinner('正在分析华尔街数据...'):
        df = get_market_data()
        current_data = df.iloc[-1]
        prev_data = df.iloc[-2]

    # --- 1. 计算核心指标 ---
    
    # A. Price Deviation (200 DMA) - SP500
    sp500_hist = df['SP500']
    ma200 = sp500_hist.rolling(window=200).mean().iloc[-1]
    price = sp500_hist.iloc[-1]
    deviation = ((price - ma200) / ma200) * 100
    
    # B. VIX
    vix = current_data['VIX']
    
    # C. Yield Curve (10Y - 2Y) (注: ^FVX是5年，Yahoo取2Y较麻烦，这里仅做逻辑演示，用10Y值做单指标或需特定Ticker)
    # 假设我们只看 10Y 趋势作为衰退信号
    yield_10y = current_data['10Y_Yield']
    
    # D. Junk Bond Spread (HYG vs IEI)
    # 简单的风险偏好指标：HYG/IEI 比率。比率上升=风险偏好上升，比率下降=避险
    credit_ratio = current_data['Junk_Bond'] / current_data['Treasury_Bond']
    credit_change = (credit_ratio - (df['Junk_Bond'].iloc[-2]/df['Treasury_Bond'].iloc[-2])) * 100

    # E. Market Breadth (RSP vs SPY Relative Strength)
    breadth_ratio = current_data['Breadth_RSP'] / current_data['Breadth_SPY']
    breadth_ma50 = (df['Breadth_RSP']/df['Breadth_SPY']).rolling(window=50).mean().iloc[-1]
    breadth_score = "Healthy" if breadth_ratio > breadth_ma50 else "Weak"

    # --- 2. 计算综合风险评分 (0-100) ---
    # 这是一个简化的算法逻辑
    risk_score = 50 
    
    # VIX 贡献
    if vix < 15: risk_score += 15 # 极度贪婪/自满
    elif vix > 30: risk_score -= 20 # 恐慌
    
    # 偏离度贡献
    if deviation > 10: risk_score += 10 # 过热
    elif deviation < -10: risk_score -= 10 # 超卖
    
    # 最终评级
    risk_label = "Neutral"
    risk_color = "gray"
    if risk_score > 70: 
        risk_label = "Extreme Greed (High Risk)"
        risk_color = "#ef4444" # Red
    elif risk_score < 30: 
        risk_label = "Extreme Fear (Buying Opp)"
        risk_color = "#22c55e" # Green
    else: 
        risk_label = "Moderate"
        risk_color = "#eab308" # Yellow

    # --- 3. UI 布局 ---
    
    # 仪表盘头部 (综合评分)
    st.markdown(f"""
    <div style="text-align: center; padding: 20px; background-color: #262730; border-radius: 10px; margin-bottom: 20px; border-left: 5px solid {risk_color}">
        <h2 style="margin:0">Market Sentiment</h2>
        <h1 style="color: {risk_color}; font-size: 48px; margin:0">{risk_label}</h1>
        <p>Composite Score Analysis</p>
    </div>
    """, unsafe_allow_html=True)

    # 指标卡片 (两列布局)
    col1, col2 = st.columns(2)

    with col1:
        # 指标 1: Price Deviation
        st.markdown(f"""
        <div class="metric-card">
            <h4>📉 Price vs 200DMA</h4>
            <h2 style="color: {'#ef4444' if deviation > 10 else '#22c55e'}">{deviation:.2f}%</h2>
            <p>SPX Deviation from 200-Day Mean</p>
        </div>
        """, unsafe_allow_html=True)
        
        # 指标 2: Junk Bond (Risk Appetite)
        st.markdown(f"""
        <div class="metric-card">
            <h4>🔥 Credit Appetite</h4>
            <h2 style="color: {'#22c55e' if credit_change > 0 else '#ef4444'}">{'Bullish' if credit_change > 0 else 'Bearish'}</h2>
            <p>HYG/IEI Ratio Change</p>
        </div>
        """, unsafe_allow_html=True)
        
        # 指标 3: Put/Call (Mockup for now)
        st.markdown(f"""
        <div class="metric-card">
            <h4>⚖️ Put/Call Ratio</h4>
            <h2 style="color: #eab308">0.44 (Demo)</h2>
            <p>Need CBOE API for Real-time</p>
        </div>
        """, unsafe_allow_html=True)

    with col2:
        # 指标 4: VIX
        st.markdown(f"""
        <div class="metric-card">
            <h4>⚡ VIX Index</h4>
            <h2 style="color: {'#ef4444' if vix > 20 else '#22c55e'}">{vix:.2f}</h2>
            <p>Volatility / Fear Gauge</p>
        </div>
        """, unsafe_allow_html=True)

        # 指标 5: Market Breadth
        st.markdown(f"""
        <div class="metric-card">
            <h4>📊 Market Breadth</h4>
            <h2 style="color: {'#22c55e' if breadth_score == 'Healthy' else '#ef4444'}">{breadth_score}</h2>
            <p>RSP (Equal Weight) Strength</p>
        </div>
        """, unsafe_allow_html=True)

        # 指标 6: 10Y Yield
        st.markdown(f"""
        <div class="metric-card">
            <h4>🔁 10Y Yield</h4>
            <h2>{yield_10y:.2f}%</h2>
            <p>Interest Rate Gravity</p>
        </div>
        """, unsafe_allow_html=True)

    # --- 图表区域 (可选) ---
    st.markdown("---")
    st.subheader("Trends (Last 1 Year)")
    chart_tab1, chart_tab2 = st.tabs(["S&P 500", "VIX"])
    
    with chart_tab1:
        st.line_chart(df['SP500'])
    with chart_tab2:
        st.line_chart(df['VIX'])

except Exception as e:
    st.error(f"Error fetching data: {e}")
    st.info("Check your internet connection or API limits.")

