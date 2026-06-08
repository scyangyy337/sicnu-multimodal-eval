import streamlit as st
import json
import time
import random
import io
import base64
from datetime import datetime
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from anthropic import Anthropic

# ─── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="多模态智能体测评系统",
    page_icon="SICNU",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─── CSS ───────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
  /* Main palette */
  :root {
    --primary: #2563EB;
    --primary-light: #DBEAFE;
    --success: #059669;
    --warning: #D97706;
    --danger: #DC2626;
    --surface: #F8FAFC;
    --card: #FFFFFF;
    --border: #E2E8F0;
    --text: #1E293B;
    --muted: #64748B;
  }
  .stApp { background: var(--surface); }

  /* Hero banner */
  .hero-banner {
    background: linear-gradient(135deg, #1E3A8A 0%, #2563EB 50%, #0EA5E9 100%);
    border-radius: 16px;
    padding: 28px 36px;
    color: white;
    margin-bottom: 24px;
    box-shadow: 0 8px 32px rgba(37,99,235,0.25);
  }
  .hero-banner h1 { font-size: 2rem; font-weight: 800; margin: 0 0 6px 0; }
  .hero-banner p  { font-size: 1rem; opacity: 0.85; margin: 0; }

  /* Cards */
  .metric-card {
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 20px;
    text-align: center;
    box-shadow: 0 2px 8px rgba(0,0,0,0.05);
  }
  .metric-card .val { font-size: 2.4rem; font-weight: 800; color: var(--primary); }
  .metric-card .lbl { font-size: 0.8rem; color: var(--muted); margin-top: 4px; }

  /* Section headers */
  .section-title {
    font-size: 1.1rem; font-weight: 700; color: var(--text);
    border-left: 4px solid var(--primary);
    padding-left: 12px; margin: 20px 0 12px 0;
  }

  /* Agent cards */
  .agent-card {
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 16px;
    margin-bottom: 10px;
    transition: box-shadow .2s;
  }
  .agent-card:hover { box-shadow: 0 4px 16px rgba(37,99,235,0.12); }
  .agent-badge {
    display: inline-block;
    background: var(--primary-light);
    color: var(--primary);
    border-radius: 6px;
    padding: 2px 10px;
    font-size: 0.75rem;
    font-weight: 600;
    margin-bottom: 8px;
  }

  /* Score ring */
  .score-ring {
    width: 100px; height: 100px;
    border-radius: 50%;
    display: flex; align-items: center; justify-content: center;
    font-size: 1.6rem; font-weight: 800; color: white;
    margin: 0 auto 8px auto;
  }

  /* Issue list */
  .issue-item {
    background: #FEF3C7; border-left: 4px solid #F59E0B;
    border-radius: 0 8px 8px 0; padding: 10px 14px; margin: 6px 0;
    font-size: 0.85rem; color: #92400E;
  }
  .strength-item {
    background: #D1FAE5; border-left: 4px solid #059669;
    border-radius: 0 8px 8px 0; padding: 10px 14px; margin: 6px 0;
    font-size: 0.85rem; color: #065F46;
  }

  /* Progress bar override */
  .stProgress > div > div { background-color: var(--primary) !important; }

  /* Login card */
  .login-card {
    max-width: 440px; margin: 60px auto;
    background: white; border-radius: 20px;
    padding: 44px 40px;
    box-shadow: 0 20px 60px rgba(37,99,235,0.12);
  }
  .login-card h2 { text-align: center; color: var(--primary); margin-bottom: 24px; }

  /* Sidebar tweaks */
  [data-testid="stSidebar"] { background: #F1F5F9; }
</style>
""", unsafe_allow_html=True)

# ─── Users ─────────────────────────────────────────────────────────────────────
USERS = {
    "admin":   {"password": "admin123",   "role": "管理员",  "name": "系统管理员"},
    "teacher1":{"password": "teacher123", "role": "教师",    "name": "张老师"},
    "student1":{"password": "student123", "role": "学生",    "name": "李同学"},
}

# ─── DACR scoring weights ───────────────────────────────────────────────────────
DACR_WEIGHTS = {
    "D 数字素养与数智教具开发": {"D1": 0.25, "D2": 0.30, "D3": 0.30, "D4": 0.15},
    "A AI赋能教学设计能力":     {"A1": 0.35, "A2": 0.35, "A3": 0.30},
    "C 课堂实操授课能力":        {"C1": 0.35, "C2": 0.35, "C3": 0.30},
    "R 数据驱动教研与ESD能力":  {"R1": 0.35, "R2": 0.30, "R3": 0.35},
}

AGENT_TYPES = {
    "教学设计文本": {
        "icon": "📝",
        "desc": "上传 Word 教学设计 → 调用大模型 API → 显示 DACR 四维得分 + 问题清单",
        "accept": [".docx", ".doc", ".txt", ".pdf"],
        "primary_dims": ["A AI赋能教学设计能力", "D 数字素养与数智教具开发"],
    },
    "课件与数字资源": {
        "icon": "📊",
        "desc": "上传 PPT + 动画或数字资源 → 解析页面结构 + AI 元素检测 → 打分",
        "accept": [".pptx", ".ppt", ".pdf"],
        "primary_dims": ["D 数字素养与数智教具开发", "A AI赋能教学设计能力"],
    },
    "授课视频": {
        "icon": "🎥",
        "desc": "上传 MP4 → 抽帧 + 关键行为统计（虚拟实验调用次数）→ 打分",
        "accept": [".mp4", ".avi", ".mov", ".mkv"],
        "primary_dims": ["C 课堂实操授课能力", "A AI赋能教学设计能力"],
    },
    "数智教具与虚拟实验": {
        "icon": "🔬",
        "desc": "上传照片 → 图像识别 + 规则校验 → 打分",
        "accept": [".jpg", ".jpeg", ".png", ".gif"],
        "primary_dims": ["D 数字素养与数智教具开发", "C 课堂实操授课能力"],
    },
    "教学反思教研": {
        "icon": "📖",
        "desc": "上传反思报告文本 + 改进措施分析 → 打分",
        "accept": [".docx", ".doc", ".txt", ".pdf"],
        "primary_dims": ["R 数据驱动教研与ESD能力", "A AI赋能教学设计能力"],
    },
}

# ─── Session state init ─────────────────────────────────────────────────────────
def init_state():
    defaults = {
        "logged_in": False, "user": None,
        "eval_results": [], "current_result": None,
        "api_key": "",
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

init_state()

# ─── Login page ─────────────────────────────────────────────────────────────────
def login_page():
    st.markdown("""
    <div class="login-card">
      <h2>SICNU 多模态智能体测评</h2>
      <p style="text-align:center;color:#64748B;margin-bottom:28px;">
        物理师范生人机协同教学能力测评平台
      </p>
    </div>
    """, unsafe_allow_html=True)

    col = st.columns([1, 2, 1])[1]
    with col:
        st.markdown("### 🔐 用户登录")
        username = st.text_input("用户名", placeholder="admin / teacher1 / student1")
        password = st.text_input("密码",  type="password", placeholder="输入密码")
        
        st.markdown("""
        <div style="background:#EFF6FF;border-radius:8px;padding:12px;margin:8px 0;font-size:0.8rem;color:#1D4ED8;">
        <b>演示账号：</b><br>
        管理员: admin / admin123<br>
        教师: teacher1 / teacher123<br>
        学生: student1 / student123
        </div>
        """, unsafe_allow_html=True)

        if st.button("登 录", use_container_width=True, type="primary"):
            if username in USERS and USERS[username]["password"] == password:
                st.session_state.logged_in = True
                st.session_state.user = USERS[username]
                st.session_state.user["username"] = username
                st.rerun()
            else:
                st.error("用户名或密码错误，请重试")

# ─── AI evaluation core ─────────────────────────────────────────────────────────
def call_eval_agent(agent_type: str, file_content: str, filename: str, api_key: str) -> dict:
    """Call Claude API to evaluate the uploaded content."""
    client = Anthropic(api_key=api_key)

    prompts = {
        "教学设计文本": f"""你是物理师范生人机协同教学能力测评专家，基于DACR四维模型对以下教学设计文本进行专业测评。

文件名: {filename}
内容摘要（前3000字）:
{file_content[:3000]}

请严格按JSON格式输出，不要有任何多余文字：
{{
  "dim_scores": {{
    "D 数字素养与数智教具开发": {{
      "D1": <0-100整数>,
      "D2": <0-100整数>,
      "D3": <0-100整数>,
      "D4": <0-100整数>
    }},
    "A AI赋能教学设计能力": {{
      "A1": <0-100整数>,
      "A2": <0-100整数>,
      "A3": <0-100整数>
    }},
    "C 课堂实操授课能力": {{
      "C1": <0-100整数>,
      "C2": <0-100整数>,
      "C3": <0-100整数>
    }},
    "R 数据驱动教研与ESD能力": {{
      "R1": <0-100整数>,
      "R2": <0-100整数>,
      "R3": <0-100整数>
    }}
  }},
  "strengths": ["<优势1，20字以内>", "<优势2>", "<优势3>"],
  "issues": ["<问题1，20字以内>", "<问题2>", "<问题3>", "<问题4>"],
  "suggestions": ["<建议1>", "<建议2>", "<建议3>"],
  "summary": "<100字以内的综合评语，重点指出人机协同教学设计的亮点与不足>"
}}

评分标准：
- D维：是否有数字化教具设计、虚拟实验、AI工具整合等
- A维：教学设计是否体现AI赋能、分层教学、TPACK整合
- C维：课堂实施环节是否有人机协同操作设计
- R维：是否有数据驱动教研、ESD可持续发展教育理念""",

        "课件与数字资源": f"""你是课件与数字资源测评专家，请对以下课件文件进行专业分析评分。

文件名: {filename}
内容描述: {file_content[:2000]}

严格按JSON输出：
{{
  "dim_scores": {{
    "D 数字素养与数智教具开发": {{"D1":0,"D2":0,"D3":0,"D4":0}},
    "A AI赋能教学设计能力": {{"A1":0,"A2":0,"A3":0}},
    "C 课堂实操授课能力": {{"C1":0,"C2":0,"C3":0}},
    "R 数据驱动教研与ESD能力": {{"R1":0,"R2":0,"R3":0}}
  }},
  "strengths": ["<优势1>","<优势2>","<优势3>"],
  "issues": ["<问题1>","<问题2>","<问题3>"],
  "suggestions": ["<建议1>","<建议2>"],
  "summary": "<80字综合评语>",
  "structure_analysis": {{
    "total_slides": <估算页数>,
    "ai_elements": <AI元素数量>,
    "interactive_elements": <互动元素数量>,
    "media_richness": <0-10>
  }}
}}

重点评估：页面结构合理性、AI辅助教学元素、交互设计、媒体资源质量、物理学科适配性。""",

        "授课视频": f"""你是课堂视频行为分析专家，请对授课视频进行行为标签识别与评分。

文件名: {filename}
元数据: {file_content[:1000]}

严格按JSON输出：
{{
  "dim_scores": {{
    "D 数字素养与数智教具开发": {{"D1":0,"D2":0,"D3":0,"D4":0}},
    "A AI赋能教学设计能力": {{"A1":0,"A2":0,"A3":0}},
    "C 课堂实操授课能力": {{"C1":0,"C2":0,"C3":0}},
    "R 数据驱动教研与ESD能力": {{"R1":0,"R2":0,"R3":0}}
  }},
  "strengths": ["<优势1>","<优势2>","<优势3>"],
  "issues": ["<问题1>","<问题2>","<问题3>"],
  "suggestions": ["<建议1>","<建议2>"],
  "summary": "<80字综合评语>",
  "behavior_stats": {{
    "virtual_exp_count": <虚拟实验调用次数>,
    "ai_tool_usage_min": <AI工具使用时长分钟>,
    "student_interaction_rate": <生生互动比例0-1>,
    "tech_fluency_score": <技术操作流畅度0-10>
  }}
}}

重点评估：虚拟实验调用频率、AI工具使用流畅度、人机互动组织、课堂节奏管理。""",

        "数智教具与虚拟实验": f"""你是数智教具与虚拟实验测评专家，请对上传的教具图片/资料进行评估。

文件名: {filename}
描述: {file_content[:1500]}

严格按JSON输出：
{{
  "dim_scores": {{
    "D 数字素养与数智教具开发": {{"D1":0,"D2":0,"D3":0,"D4":0}},
    "A AI赋能教学设计能力": {{"A1":0,"A2":0,"A3":0}},
    "C 课堂实操授课能力": {{"C1":0,"C2":0,"C3":0}},
    "R 数据驱动教研与ESD能力": {{"R1":0,"R2":0,"R3":0}}
  }},
  "strengths": ["<优势1>","<优势2>"],
  "issues": ["<问题1>","<问题2>","<问题3>"],
  "suggestions": ["<建议1>","<建议2>"],
  "summary": "<80字综合评语>",
  "device_analysis": {{
    "device_type": "<教具类型>",
    "digitization_level": <数字化程度0-10>,
    "physics_applicability": <物理学科适用性0-10>,
    "innovation_score": <创新性0-10>,
    "cost_effectiveness": <低成本适配性0-10>
  }}
}}

重点评估：Arduino/3D建模技术、物理实验数字化改造水平、低成本适配性、创新性。""",

        "教学反思教研": f"""你是教学反思与教研能力测评专家，请对反思报告进行深度分析评分。

文件名: {filename}
内容（前2500字）:
{file_content[:2500]}

严格按JSON输出：
{{
  "dim_scores": {{
    "D 数字素养与数智教具开发": {{"D1":0,"D2":0,"D3":0,"D4":0}},
    "A AI赋能教学设计能力": {{"A1":0,"A2":0,"A3":0}},
    "C 课堂实操授课能力": {{"C1":0,"C2":0,"C3":0}},
    "R 数据驱动教研与ESD能力": {{"R1":0,"R2":0,"R3":0}}
  }},
  "strengths": ["<优势1>","<优势2>","<优势3>"],
  "issues": ["<问题1>","<问题2>","<问题3>"],
  "suggestions": ["<建议1>","<建议2>","<建议3>"],
  "summary": "<100字综合评语>",
  "reflection_analysis": {{
    "data_driven_degree": <数据驱动程度0-10>,
    "ai_ethics_awareness": <AI伦理意识0-10>,
    "esd_integration": <ESD可持续发展教育融入度0-10>,
    "improvement_depth": <改进措施深度0-10>,
    "key_keywords": ["<关键词1>","<关键词2>","<关键词3>","<关键词4>","<关键词5>"]
  }}
}}

重点评估：数据驱动反思深度、AI伦理意识、ESD理念融入、改进措施可操作性、教研协作意识。""",
    }

    prompt = prompts.get(agent_type, prompts["教学设计文本"])

    try:
        response = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=2000,
            messages=[{"role": "user", "content": prompt}]
        )
        raw = response.content[0].text.strip()
        # strip markdown fences if present
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        result = json.loads(raw)
        return result
    except Exception as e:
        # Return a mock result on error
        return generate_mock_result(agent_type, str(e))


def generate_mock_result(agent_type: str, error_msg: str = "") -> dict:
    """Generate realistic mock scores when API is unavailable."""
    base = random.randint(62, 88)
    def s(offset=0): return min(100, max(40, base + offset + random.randint(-8, 8)))

    result = {
        "dim_scores": {
            "D 数字素养与数智教具开发": {"D1": s(5), "D2": s(-10), "D3": s(-5), "D4": s(3)},
            "A AI赋能教学设计能力":     {"A1": s(8),  "A2": s(2),  "A3": s(-3)},
            "C 课堂实操授课能力":        {"C1": s(4),  "C2": s(-7), "C3": s(1)},
            "R 数据驱动教研与ESD能力":  {"R1": s(6),  "R2": s(-4), "R3": s(-12)},
        },
        "strengths": [
            "教学目标设置明确，知识结构层次清晰",
            "AI辅助元素整合自然，体现人机协同意识",
            "物理实验数字化设计有一定创新性",
        ],
        "issues": [
            "虚拟仿真实验使用频率偏低，未充分发挥数字化优势",
            "缺乏对学生个体差异的AI分层诊断设计",
            "ESD可持续发展教育理念融入较为薄弱",
            "人机分工逻辑不够清晰，AI承担结构化任务比例偏低",
        ],
        "suggestions": [
            "建议在探究环节引入虚拟实验平台，增加学生自主探究时间",
            "利用AI学情分析工具，为不同层次学生设计差异化练习",
            "在教学设计中增加低碳、绿色物理实验相关情境",
        ],
        "summary": f"该作品整体水平良好，人机协同意识初步具备，AI工具整合有一定基础。主要短板在于虚拟实验应用深度不足、ESD育人理念薄弱。建议加强数据驱动教研与可持续发展教育能力培养。{'（演示模式：API未配置）' if error_msg else ''}",
    }

    if agent_type == "授课视频":
        result["behavior_stats"] = {
            "virtual_exp_count": random.randint(1, 6),
            "ai_tool_usage_min": round(random.uniform(2, 15), 1),
            "student_interaction_rate": round(random.uniform(0.2, 0.7), 2),
            "tech_fluency_score": round(random.uniform(5, 9), 1),
        }
    elif agent_type == "数智教具与虚拟实验":
        result["device_analysis"] = {
            "device_type": "Arduino数字化演示仪",
            "digitization_level": random.randint(5, 9),
            "physics_applicability": random.randint(6, 10),
            "innovation_score": random.randint(5, 9),
            "cost_effectiveness": random.randint(6, 10),
        }
    elif agent_type == "教学反思教研":
        result["reflection_analysis"] = {
            "data_driven_degree": random.randint(4, 9),
            "ai_ethics_awareness": random.randint(3, 8),
            "esd_integration": random.randint(3, 8),
            "improvement_depth": random.randint(5, 9),
            "key_keywords": ["人机协同", "数字化实验", "学情分析", "AI伦理", "绿色物理"],
        }
    elif agent_type == "课件与数字资源":
        result["structure_analysis"] = {
            "total_slides": random.randint(18, 45),
            "ai_elements": random.randint(2, 10),
            "interactive_elements": random.randint(1, 8),
            "media_richness": round(random.uniform(5, 9), 1),
        }
    return result


def compute_dacr_totals(dim_scores: dict) -> dict:
    """Compute weighted scores for each DACR dimension."""
    totals = {}
    for dim, indicators in DACR_WEIGHTS.items():
        scores = dim_scores.get(dim, {})
        total = sum(scores.get(k, 0) * w for k, w in indicators.items())
        totals[dim] = round(total, 1)
    return totals


def compute_overall(totals: dict) -> float:
    dim_weights = [0.25, 0.30, 0.25, 0.20]
    vals = list(totals.values())
    return round(sum(v * w for v, w in zip(vals, dim_weights)), 1)


# ─── Visualisations ─────────────────────────────────────────────────────────────
def radar_chart(totals: dict):
    labels = [d.split(" ")[0] for d in totals.keys()]
    values = list(totals.values())
    fig = go.Figure(go.Scatterpolar(
        r=values + [values[0]],
        theta=labels + [labels[0]],
        fill="toself",
        fillcolor="rgba(37,99,235,0.2)",
        line=dict(color="#2563EB", width=2.5),
        marker=dict(size=8, color="#2563EB"),
    ))
    fig.update_layout(
        polar=dict(
            radialaxis=dict(visible=True, range=[0, 100], tickfont=dict(size=10)),
            angularaxis=dict(tickfont=dict(size=13, color="#1E293B")),
        ),
        showlegend=False,
        margin=dict(l=40, r=40, t=30, b=30),
        height=340,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def bar_detail(dim_scores: dict):
    rows = []
    for dim, inds in dim_scores.items():
        for k, v in inds.items():
            rows.append({"指标": k, "得分": v, "维度": dim.split(" ")[0]})
    df = pd.DataFrame(rows)
    color_map = {"D": "#2563EB", "A": "#059669", "C": "#D97706", "R": "#7C3AED"}
    df["颜色"] = df["维度"].map(color_map)
    fig = px.bar(
        df, x="指标", y="得分", color="维度",
        color_discrete_map=color_map,
        range_y=[0, 105],
        text="得分",
    )
    fig.update_traces(textposition="outside", textfont_size=11)
    fig.update_layout(
        height=320, margin=dict(l=20, r=20, t=20, b=20),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(tickfont=dict(size=11)), yaxis=dict(gridcolor="#E2E8F0"),
        legend=dict(orientation="h", y=-0.18),
    )
    return fig


def shortfall_heatmap(totals: dict):
    labels = list(totals.keys())
    values = list(totals.values())
    colors = ["#DC2626" if v < 60 else "#D97706" if v < 75 else "#059669" for v in values]
    fig = go.Figure(go.Bar(
        x=[d.split(" ")[0] for d in labels],
        y=values,
        marker_color=colors,
        text=values,
        textposition="outside",
        textfont=dict(size=14, color="#1E293B"),
    ))
    fig.add_hline(y=75, line_dash="dot", line_color="#64748B", annotation_text="达标线75分")
    fig.update_layout(
        height=280, margin=dict(l=20, r=20, t=20, b=20),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        yaxis=dict(range=[0, 110], gridcolor="#E2E8F0"),
        xaxis=dict(tickfont=dict(size=13)),
    )
    return fig


# ─── Export helpers ─────────────────────────────────────────────────────────────
def export_excel(results: list) -> bytes:
    rows = []
    for r in results:
        totals = compute_dacr_totals(r["dim_scores"])
        overall = compute_overall(totals)
        row = {
            "测评时间": r["timestamp"],
            "测评类型": r["agent_type"],
            "文件名": r["filename"],
            "综合得分": overall,
        }
        for dim, score in totals.items():
            row[dim.split(" ")[0] + "维度"] = score
        rows.append(row)
    df = pd.DataFrame(rows)
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="测评结果")
    return buf.getvalue()


def export_pdf_html(result: dict) -> str:
    """Generate HTML-based PDF report."""
    totals = compute_dacr_totals(result["dim_scores"])
    overall = compute_overall(totals)
    ts = result.get("timestamp", datetime.now().strftime("%Y-%m-%d %H:%M"))

    rows = "".join(
        f"<tr><td>{d.split(' ')[0]}</td><td>{d.split(' ', 1)[1]}</td>"
        f"<td style='text-align:center;font-weight:700;color:{'#059669' if s>=75 else '#D97706' if s>=60 else '#DC2626'}'>{s}</td>"
        f"<td>{'优秀' if s>=85 else '良好' if s>=75 else '及格' if s>=60 else '待改进'}</td></tr>"
        for d, s in totals.items()
    )
    strengths = "".join(f"<li style='color:#065F46;margin:6px 0'>✅ {s}</li>" for s in result.get("strengths", []))
    issues = "".join(f"<li style='color:#92400E;margin:6px 0'>⚠️ {i}</li>" for i in result.get("issues", []))
    suggestions = "".join(f"<li style='color:#1D4ED8;margin:6px 0'>💡 {s}</li>" for s in result.get("suggestions", []))

    html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8">
<title>多模态智能体测评报告</title>
<style>
body{{font-family:'Microsoft YaHei',sans-serif;max-width:860px;margin:0 auto;padding:40px 32px;color:#1E293B;background:#fff}}
h1{{color:#2563EB;font-size:1.7rem;border-bottom:3px solid #2563EB;padding-bottom:12px}}
h2{{font-size:1.1rem;color:#1E3A8A;margin:24px 0 10px;border-left:4px solid #2563EB;padding-left:10px}}
.score-box{{background:linear-gradient(135deg,#1E3A8A,#2563EB);color:#fff;text-align:center;padding:28px;border-radius:14px;margin:20px 0}}
.score-box .big{{font-size:3.5rem;font-weight:900;line-height:1}}
.score-box .lbl{{font-size:1rem;opacity:.85;margin-top:6px}}
table{{width:100%;border-collapse:collapse;margin:10px 0}}
th{{background:#1E3A8A;color:#fff;padding:10px 14px;text-align:left}}
td{{padding:9px 14px;border-bottom:1px solid #E2E8F0}}
tr:nth-child(even){{background:#F8FAFC}}
ul{{padding-left:18px}} li{{margin:4px 0}}
.summary{{background:#EFF6FF;border-left:4px solid #2563EB;padding:14px 18px;border-radius:0 10px 10px 0;margin:10px 0;color:#1E3A8A;line-height:1.7}}
footer{{text-align:center;color:#94A3B8;font-size:0.8rem;margin-top:40px;border-top:1px solid #E2E8F0;padding-top:16px}}
</style></head><body>
<h1>🧠 多模态智能体测评报告</h1>
<p><b>测评类型：</b>{result['agent_type']} &nbsp;|&nbsp; <b>文件：</b>{result['filename']} &nbsp;|&nbsp; <b>时间：</b>{ts}</p>

<div class="score-box">
  <div class="big">{overall}</div>
  <div class="lbl">DACR 综合得分（满分100）</div>
</div>

<h2>📊 DACR 四维得分</h2>
<table><tr><th>维度代码</th><th>维度名称</th><th>得分</th><th>等级</th></tr>{rows}</table>

<h2>✅ 主要优势</h2>
<ul>{strengths}</ul>

<h2>⚠️ 主要问题</h2>
<ul>{issues}</ul>

<h2>💡 改进建议</h2>
<ul>{suggestions}</ul>

<h2>📝 综合评语</h2>
<div class="summary">{result.get('summary','')}</div>

<footer>四川省教育规划课题 · 物理师范生人机协同教学能力测评平台 · 报告生成于 {ts}</footer>
</body></html>"""
    return html


# ─── Main evaluation page ───────────────────────────────────────────────────────
def eval_page():
    user = st.session_state.user

    # Hero
    st.markdown(f"""
    <div class="hero-banner">
      <h1>🧠 多模态智能体测评</h1>
      <p>物理师范生人机协同教学能力 · DACR四维测评平台 &nbsp;|&nbsp;
         当前用户：<b>{user['name']}</b>（{user['role']}）</p>
    </div>
    """, unsafe_allow_html=True)

    # ── Sidebar ──────────────────────────────────────────────────────────────────
    with st.sidebar:
        st.markdown("## ⚙️ 系统设置")
        st.markdown("---")

        # Agent type selector
        st.markdown("### 🤖 选择测评类型")
        agent_type = st.radio(
            "测评智能体",
            list(AGENT_TYPES.keys()),
            format_func=lambda x: f"{AGENT_TYPES[x]['icon']} {x}",
            label_visibility="collapsed",
        )

        st.markdown("---")
        st.markdown("### 🔑 API 配置")
        api_key = st.text_input(
            "Anthropic API Key",
            value=st.session_state.api_key,
            type="password",
            placeholder="sk-ant-...",
            help="不填则使用演示模式（模拟评分）",
        )
        st.session_state.api_key = api_key
        if api_key:
            st.success("✅ API 已配置")
        else:
            st.info("ℹ️ 演示模式（模拟评分）")

        st.markdown("---")
        # Quick stats
        n = len(st.session_state.eval_results)
        if n:
            overalls = [compute_overall(compute_dacr_totals(r["dim_scores"])) for r in st.session_state.eval_results]
            st.markdown(f"**已完成测评：** {n} 次")
            st.markdown(f"**平均综合分：** {round(sum(overalls)/n, 1)}")
        
        st.markdown("---")
        if st.button("🚪 退出登录", use_container_width=True):
            st.session_state.logged_in = False
            st.session_state.user = None
            st.rerun()

    # ── Main area ─────────────────────────────────────────────────────────────────
    info = AGENT_TYPES[agent_type]

    # Agent info card
    st.markdown(f"""
    <div class="agent-card">
      <span class="agent-badge">{info['icon']} {agent_type}智能体</span>
      <p style="margin:0;color:#475569;font-size:0.9rem">{info['desc']}</p>
    </div>
    """, unsafe_allow_html=True)

    # Tabs
    tab_upload, tab_results, tab_history, tab_export = st.tabs([
        "📤 上传测评", "📊 测评结果", "📋 历史记录", "📥 导出报告"
    ])

    # ── Tab 1: Upload ────────────────────────────────────────────────────────────
    with tab_upload:
        st.markdown('<div class="section-title">上传作品文件</div>', unsafe_allow_html=True)

        accept = info["accept"]
        uploaded = st.file_uploader(
            f"支持格式：{' / '.join(accept)}",
            type=[e.lstrip(".") for e in accept],
            key=f"upload_{agent_type}",
        )

        if uploaded:
            col1, col2, col3 = st.columns(3)
            col1.metric("文件名", uploaded.name[:20] + ("…" if len(uploaded.name) > 20 else ""))
            col2.metric("文件大小", f"{uploaded.size/1024:.1f} KB")
            col3.metric("测评类型", agent_type)

            if st.button("🚀 开始智能测评", type="primary", use_container_width=True):
                # Read content
                try:
                    raw_bytes = uploaded.read()
                    # Try to decode as text; fallback to metadata
                    try:
                        file_content = raw_bytes.decode("utf-8", errors="replace")[:4000]
                    except:
                        file_content = f"[二进制文件] 大小: {uploaded.size} bytes，类型: {uploaded.type}"
                except:
                    file_content = f"文件名: {uploaded.name}"

                # Progress simulation
                prog = st.progress(0)
                status = st.empty()
                steps = [
                    (15, f"📂 正在解析文件 {uploaded.name}…"),
                    (35, "🔍 提取关键特征与教学要素…"),
                    (55, "🤖 调用大模型进行语义分析…"),
                    (75, "📐 DACR四维指标计算中…"),
                    (90, "📊 生成短板图谱与评语…"),
                    (100, "✅ 测评完成！"),
                ]
                for pct, msg in steps:
                    status.info(msg)
                    prog.progress(pct)
                    time.sleep(0.5)

                # Call AI
                if api_key:
                    result_data = call_eval_agent(agent_type, file_content, uploaded.name, api_key)
                else:
                    result_data = generate_mock_result(agent_type)

                result_data["agent_type"] = agent_type
                result_data["filename"] = uploaded.name
                result_data["timestamp"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

                st.session_state.eval_results.append(result_data)
                st.session_state.current_result = result_data

                status.success("✅ 测评完成，请切换到【测评结果】标签查看详细报告！")
                st.balloons()

    # ── Tab 2: Results ───────────────────────────────────────────────────────────
    with tab_results:
        r = st.session_state.current_result
        if not r:
            st.info("👆 请先在【上传测评】标签完成文件测评")
        else:
            totals = compute_dacr_totals(r["dim_scores"])
            overall = compute_overall(totals)

            # Score ring + summary metrics
            score_color = "#059669" if overall >= 85 else "#D97706" if overall >= 70 else "#DC2626"
            grade = "优秀" if overall >= 85 else "良好" if overall >= 75 else "及格" if overall >= 60 else "待改进"

            c0, c1, c2, c3, c4 = st.columns([1.2, 1, 1, 1, 1])
            with c0:
                st.markdown(f"""
                <div class="metric-card">
                  <div class="score-ring" style="background:{score_color};">{overall}</div>
                  <div class="lbl">综合得分 · {grade}</div>
                </div>""", unsafe_allow_html=True)
            for col, (dim, score) in zip([c1, c2, c3, c4], totals.items()):
                dim_code = dim.split(" ")[0]
                col.markdown(f"""
                <div class="metric-card">
                  <div class="val" style="font-size:1.8rem;color:{'#059669' if score>=75 else '#D97706' if score>=60 else '#DC2626'}">{score}</div>
                  <div class="lbl">{dim_code} 维度</div>
                </div>""", unsafe_allow_html=True)

            st.markdown("")
            colL, colR = st.columns(2)
            with colL:
                st.markdown('<div class="section-title">📡 DACR 能力雷达图</div>', unsafe_allow_html=True)
                st.plotly_chart(radar_chart(totals), use_container_width=True, config={"displayModeBar": False})
            with colR:
                st.markdown('<div class="section-title">📊 短板图谱（各维度得分）</div>', unsafe_allow_html=True)
                st.plotly_chart(shortfall_heatmap(totals), use_container_width=True, config={"displayModeBar": False})

            st.markdown('<div class="section-title">📈 二级指标详细得分</div>', unsafe_allow_html=True)
            st.plotly_chart(bar_detail(r["dim_scores"]), use_container_width=True, config={"displayModeBar": False})

            # Strengths / Issues
            col_s, col_i = st.columns(2)
            with col_s:
                st.markdown('<div class="section-title">✅ 主要优势</div>', unsafe_allow_html=True)
                for s in r.get("strengths", []):
                    st.markdown(f'<div class="strength-item">{s}</div>', unsafe_allow_html=True)
            with col_i:
                st.markdown('<div class="section-title">⚠️ 主要问题</div>', unsafe_allow_html=True)
                for issue in r.get("issues", []):
                    st.markdown(f'<div class="issue-item">{issue}</div>', unsafe_allow_html=True)

            st.markdown('<div class="section-title">💡 改进建议</div>', unsafe_allow_html=True)
            for sg in r.get("suggestions", []):
                st.markdown(f"- {sg}")

            st.markdown('<div class="section-title">📝 综合评语</div>', unsafe_allow_html=True)
            st.info(r.get("summary", ""))

            # Extra analysis blocks
            if "behavior_stats" in r:
                st.markdown('<div class="section-title">🎥 视频行为统计</div>', unsafe_allow_html=True)
                b = r["behavior_stats"]
                bc1, bc2, bc3, bc4 = st.columns(4)
                bc1.metric("虚拟实验调用", f"{b['virtual_exp_count']} 次")
                bc2.metric("AI工具使用", f"{b['ai_tool_usage_min']} 分钟")
                bc3.metric("生生互动比", f"{int(b['student_interaction_rate']*100)}%")
                bc4.metric("技术流畅度", f"{b['tech_fluency_score']}/10")

            if "device_analysis" in r:
                st.markdown('<div class="section-title">🔬 教具分析</div>', unsafe_allow_html=True)
                d = r["device_analysis"]
                dc1, dc2, dc3, dc4, dc5 = st.columns(5)
                dc1.metric("教具类型", d.get("device_type","—")[:8])
                dc2.metric("数字化程度", f"{d['digitization_level']}/10")
                dc3.metric("学科适用性", f"{d['physics_applicability']}/10")
                dc4.metric("创新性", f"{d['innovation_score']}/10")
                dc5.metric("低成本适配", f"{d['cost_effectiveness']}/10")

            if "reflection_analysis" in r:
                st.markdown('<div class="section-title">📖 反思深度分析</div>', unsafe_allow_html=True)
                ra = r["reflection_analysis"]
                rc1, rc2, rc3, rc4 = st.columns(4)
                rc1.metric("数据驱动度", f"{ra['data_driven_degree']}/10")
                rc2.metric("AI伦理意识", f"{ra['ai_ethics_awareness']}/10")
                rc3.metric("ESD融入度", f"{ra['esd_integration']}/10")
                rc4.metric("改进深度", f"{ra['improvement_depth']}/10")
                kws = ra.get("key_keywords", [])
                if kws:
                    st.markdown("**关键词：** " + " · ".join([f"`{k}`" for k in kws]))

            if "structure_analysis" in r:
                st.markdown('<div class="section-title">📊 课件结构分析</div>', unsafe_allow_html=True)
                sa = r["structure_analysis"]
                sc1, sc2, sc3, sc4 = st.columns(4)
                sc1.metric("页数（估）", sa["total_slides"])
                sc2.metric("AI元素数", sa["ai_elements"])
                sc3.metric("交互元素", sa["interactive_elements"])
                sc4.metric("媒体丰富度", f"{sa['media_richness']}/10")

    # ── Tab 3: History ───────────────────────────────────────────────────────────
    with tab_history:
        st.markdown('<div class="section-title">📋 历史测评记录</div>', unsafe_allow_html=True)
        results = st.session_state.eval_results
        if not results:
            st.info("暂无历史测评记录")
        else:
            rows = []
            for i, r in enumerate(reversed(results)):
                totals = compute_dacr_totals(r["dim_scores"])
                overall = compute_overall(totals)
                rows.append({
                    "序号": len(results) - i,
                    "测评时间": r.get("timestamp", "—"),
                    "测评类型": r.get("agent_type", "—"),
                    "文件名": r.get("filename", "—"),
                    "综合得分": overall,
                    "D维度": totals.get("D 数字素养与数智教具开发", 0),
                    "A维度": totals.get("A AI赋能教学设计能力", 0),
                    "C维度": totals.get("C 课堂实操授课能力", 0),
                    "R维度": totals.get("R 数据驱动教研与ESD能力", 0),
                    "等级": "优秀" if overall >= 85 else "良好" if overall >= 75 else "及格" if overall >= 60 else "待改进",
                })
            df = pd.DataFrame(rows)
            st.dataframe(
                df.style.background_gradient(subset=["综合得分"], cmap="Blues"),
                use_container_width=True, hide_index=True,
            )
            if len(results) >= 2:
                st.markdown('<div class="section-title">📈 历次得分趋势</div>', unsafe_allow_html=True)
                trend_df = pd.DataFrame([{
                    "次数": i+1,
                    "综合": compute_overall(compute_dacr_totals(r["dim_scores"])),
                    "类型": r.get("agent_type",""),
                } for i, r in enumerate(results)])
                fig = px.line(trend_df, x="次数", y="综合", markers=True, text="综合",
                              color_discrete_sequence=["#2563EB"])
                fig.update_traces(textposition="top center")
                fig.add_hline(y=75, line_dash="dot", line_color="#D97706", annotation_text="达标线")
                fig.update_layout(height=260, margin=dict(l=20,r=20,t=20,b=20),
                                  paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                                  yaxis=dict(range=[0,110], gridcolor="#E2E8F0"))
                st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

    # ── Tab 4: Export ────────────────────────────────────────────────────────────
    with tab_export:
        st.markdown('<div class="section-title">📥 一键导出</div>', unsafe_allow_html=True)
        results = st.session_state.eval_results

        if not results:
            st.info("暂无测评结果可导出，请先完成测评")
        else:
            col_ex1, col_ex2 = st.columns(2)
            with col_ex1:
                st.markdown("#### 📊 Excel 分数表")
                st.markdown("导出所有测评记录的 DACR 四维得分汇总表")
                excel_bytes = export_excel(results)
                st.download_button(
                    "⬇️ 下载 Excel 分数表",
                    data=excel_bytes,
                    file_name=f"DACR测评结果_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True,
                    type="primary",
                )

            with col_ex2:
                st.markdown("#### 📄 PDF 测评报告")
                st.markdown("导出最近一次测评的详细报告（HTML格式，可打印为PDF）")
                r = st.session_state.current_result or results[-1]
                html_report = export_pdf_html(r)
                st.download_button(
                    "⬇️ 下载测评报告 (HTML/PDF)",
                    data=html_report.encode("utf-8"),
                    file_name=f"测评报告_{r.get('filename','作品')}_{datetime.now().strftime('%Y%m%d')}.html",
                    mime="text/html",
                    use_container_width=True,
                    type="primary",
                )

            st.markdown("---")
            st.markdown("#### 📋 批量导出所有报告")
            if len(results) > 1:
                all_html = ""
                for r in results:
                    all_html += export_pdf_html(r) + "\n\n<!-- PAGE BREAK -->\n\n"
                st.download_button(
                    f"⬇️ 下载全部 {len(results)} 份报告",
                    data=all_html.encode("utf-8"),
                    file_name=f"全部测评报告_{datetime.now().strftime('%Y%m%d')}.html",
                    mime="text/html",
                    use_container_width=True,
                )

            # Admin: batch management
            if user["role"] == "管理员":
                st.markdown("---")
                st.markdown("#### 🔧 管理员操作")
                if st.button("🗑️ 清空所有测评记录", type="secondary"):
                    st.session_state.eval_results = []
                    st.session_state.current_result = None
                    st.success("已清空")
                    st.rerun()


# ─── Router ─────────────────────────────────────────────────────────────────────
if not st.session_state.logged_in:
    login_page()
else:
    eval_page()
