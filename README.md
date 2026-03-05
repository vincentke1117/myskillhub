# MySkillHub

个人技能工具集，收集和管理各种实用技能脚本。

## 已收录技能

### [info-aggregator](./info-aggregator/)

统一的信息聚合工具，整合多平台内容抓取、智能评分和简报生成。

**功能特性：**

- 多源抓取：RSS, Twitter, YouTube, GitHub
- 并行架构：ThreadPoolExecutor 并行抓取
- 智能评分：基于规则的评分系统
- 多格式输出：Markdown + JSON

**快速使用：**

```bash
cd info-aggregator
pip install -r requirements.txt
python scripts/run_pipeline.py --hours 24
```

详见 [info-aggregator/SKILL.md](./info-aggregator/SKILL.md)

## 目录结构

```
myskillhub/
├── README.md
├── info-aggregator/          # 信息聚合工具
│   ├── SKILL.md
│   ├── config/
│   ├── scripts/
│   ├── tests/
│   └── output/
└── ...                       # 更多技能
```

## 添加新技能

每个技能独立一个目录，包含：

- `SKILL.md` - 技能说明文档
- `scripts/` - 脚本文件
- `config/` - 配置文件（可选）
- `tests/` - 测试文件（可选）
- `requirements.txt` - Python 依赖（可选）

## 许可证

MIT
