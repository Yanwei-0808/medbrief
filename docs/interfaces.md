# 协作接口 v1

## 三人联调从这里开始

字段名、必填项、类型、响应结构以同一提交中的 [OpenAPI 文件](openapi.json) 为准。本页补充字段含义和审核时机。三种模型模式共用这份业务接口。每人可以在自己电脑运行后端，切换模型只需更改后端环境变量并重启。

| 负责模块 | 接收 | 交付 | 联调时关注 |
|---|---|---|---|
| UI（frontend） | 医生输入、Fact 数组、Plan | 已复核 Document 数组、页面修改、导出确认 | 保留资料顺序；来源位置从 1 开始。引用直接使用返回的 id。 |
| 病例 Agent（agents/case.py） | 按顺序排列的脱敏 Document | Python 函数返回 Fact 数组；HTTP 层包装为 `{"facts":[...]}` | 时间、执行状态和来源要能用同一份输入复核。 |
| 编排 Agent（agents/plan.py） | Fact 数组、场景和汇报要求 | 直接返回 Plan 对象 | slides[].ids 只引用输入中的事实。外部 API 和离线模式沿用同一组字段。 |

**共同验收样例**：[synthetic.json](../examples/synthetic.json)。按 [路演指南中的可运行调用](roadshow.md) 取出 facts、再生成 plan。UI 可以直接读取这两次响应进行开发。模型模式允许分类或页序有差异；同一份输入的原文、执行状态及来源仍需核对一致。

**合并前**：从仓库根目录运行 `python -m unittest discover -s tests -v`。涉及 HTTP 字段变更，在同一个改动中同步更新 OpenAPI、本页、生产者、消费者和对应测试。仅修改视觉样式、提示词或模型配置时沿用原有接口。

同源页面 GET /。GET /api/status 返回 version、provider、model 和 synthetic_only（配置状态）。本地服务接收 application/json；成功返回 200，模型上游调用失败返回 502，输入校验失败返回 400 和 {"error":"说明"}。请求小于 24 MB。GET /example 返回合成 Document 数组。前端持有当前资料、事实、页面、人工勾选标记；后端无磁盘会话。刷新清空，导出前请保留当前页。UI 必须在资料变化时使事实、计划、审核失效，在计划编辑后撤销导出确认。

| POST 路径 | JSON 输入 | 成功响应 |
|---|---|---|
| /api/import | {text:string} 或 {pdf:base64字符串} | {text:预遮蔽后的文本} |
| /api/extract | {documents:Document[],reviewed:true,synthetic_demo?:boolean} | {facts:Fact[]} |
| /api/plan | {facts,scene,purpose?,instruction?,minutes?,focus?,audience?,cutoff?,synthetic_demo?:boolean} | Plan |
| /api/charts | {facts:已选入页面的事实数组} | {charts:Chart[]} |
| /api/export | {documents,facts,plan,approved:true,images?:base64 PNG数组,template?:string} | PPTX 二进制 |

GET /api/templates 返回 `{default,options:[{id,label}]}`。前端用 default 预选导出模板，导出时只传 id。旧客户端省略 template 时仍使用先前的服务器模板配置或通用 16:9 版式。

Document 包含 kind 与 text 字符串。kind 使用入院、病程、护理、医嘱或医生补充。PDF 转内存文本后按行定位。前端只能提交医生复核过的文档；保留原顺序，每次追加资料后重新提取。图片必须传像素遮蔽后的结果。

Fact 包含 id、group、quote、kind、doc、line、time、record_time、status、treatment_key，支持可选布尔 highlight。doc 与 line 从 1 开始，对应脱敏文本。time 是事件时间，record_time 是书写上下文，未知用空字符串。status 可为拟行、已开立、执行有记录、待核实或空串。treatment_key 来自显式“用药：名称”或“措施：名称”，未知为 null。group 为病史、诊断、影像检查、检验、会诊、处置或病情。人工选择 highlight 决定标红。输入资料可用单独的日期行（住院第N天或年月日）。

scene 枚举 MDT、教学病例、疑难病例。Plan 含 slides、charts、focus。每页含 title、kind(text/timeline)、ids（Fact.id 有序数组）、notes（医生可改文字数组）。Chart 含 name、unit、labels、values，同下标对应一次采样。仅对明确采样时间、同名同单位且至少两个不同时间点生成趋势；同一时间数值冲突时停画该序列，保留原句供核对。导出时根据实际选入页面的事实重新计算趋势。图表和关键图片输出为独立页。

### 模块约定
- agents.case.extract(documents) -> list[Fact]；只读取已审资料，来源定位和原句不可由模型覆写。
- agents.plan.plan(facts,scene,purpose,instruction,minutes,focus,audience) -> Plan；重编是全量生成，会替换上一次手动页编辑。
- renderers.pptx.export(facts,plan,images,template_id=None) -> bytes。images 是已处理的图片字节。时间轴用原生形状、趋势用原生图表。
- 前端只依赖 HTTP 协议。新增可选字段保持旧客户端可读；改动必填字段、枚举或语义时同步更新此文档、合成例及 tests/test_flow.py。
- 各电脑合并后先跑 README 中的测试，再从首页走一次补护理记录和三场景导出。离线通路与本地模型通路分别验证。

cutoff 是可选的资料截止时间，例如“住院第3天”。启用后保留入院基本信息及同一时间体系中截止当日及之前已记录的病程。导出会核对 facts.quote 是否存在于对应脱敏文档行。
