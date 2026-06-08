# 🧠 多模态智能体测评系统（测试版）

**教育数字化转型下物理师范生人机协同教学能力测评与实践路径研究**

---

## 📋 系统简介

本系统为"多模态智能体测评"总控调度平台，基于 **DACR 四维模型** 实现物理师范生人机协同教学能力的全流程自动测评。

### DACR 四维能力模型
| 维度 | 名称 | 权重 |
|------|------|------|
| **D** | 数字素养与数智教具开发能力 | 25% |
| **A** | AI赋能物理教学设计能力 | 30% |
| **C** | 人机协同课堂实操授课能力 | 25% |
| **R** | 数据驱动教研与ESD能力 | 20% |

### 五大专项智能体
1. 📝 **教学设计文本智能体** — 上传 Word/PDF → DACR四维得分 + 问题清单
2. 📊 **课件与数字资源智能体** — 上传 PPT → 页面结构 + AI元素检测
3. 🎥 **授课视频智能体** — 上传 MP4 → 行为标签识别 + 虚拟实验统计
4. 🔬 **数智教具与虚拟实验智能体** — 上传图片 → 教具识别 + 规则校验
5. 📖 **教学反思教研智能体** — 上传反思文本 → 关键词提取 + 情感分析

---

## 🚀 Streamlit Community Cloud 部署步骤

### 第一步：GitHub 仓库
1. 在 GitHub 创建新仓库（如 `multimodal-eval`）
2. 将本项目所有文件上传：
   ```
   multimodal-eval/
   ├── app.py
   ├── requirements.txt
   ├── README.md
   └── .streamlit/
       ├── config.toml
       └── secrets.toml  ← 不要上传此文件到 GitHub！
   ```

### 第二步：Streamlit Cloud 部署
1. 访问 [share.streamlit.io](https://share.streamlit.io)
2. 登录 GitHub 账号
3. 点击 **New app** → 选择仓库 → 主文件选 `app.py`
4. 点击 **Deploy**，等待约 2-3 分钟

### 第三步：配置 API Key（可选）
在 Streamlit Cloud 控制台：
1. App 设置 → **Secrets**
2. 填入：`ANTHROPIC_API_KEY = "sk-ant-xxxxxxxx"`
3. 用户也可在界面侧边栏手动输入 API Key

---

## 🔐 默认账号

| 角色 | 用户名 | 密码 |
|------|--------|------|
| 管理员 | admin | admin123 |
| 教师 | teacher1 | teacher123 |
| 学生 | student1 | student123 |

> ⚠️ 生产环境请修改 `app.py` 中 `USERS` 字典的密码

---

## 💡 使用说明

1. 登录系统
2. 侧边栏选择测评类型（五种智能体之一）
3. 在侧边栏输入 Anthropic API Key（或使用演示模式）
4. 上传对应格式的作品文件
5. 点击"开始智能测评"
6. 查看 DACR 四维得分 + 雷达图 + 短板图谱
7. 一键导出 Excel 分数表或 HTML 测评报告（可打印为PDF）

---

## 🛠️ 本地运行

```bash
pip install -r requirements.txt
streamlit run app.py
```

---

## 📄 许可证

本项系统仅供学术研究使用。
