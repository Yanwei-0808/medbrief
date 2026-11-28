# 医汇智呈
在本机把入院记录和病程记录整理为 MDT、教学或疑难讨论的可编辑 PowerPoint。资料随浏览器刷新清空；请求在本机内存中处理。此目录就是完整仓库根目录。

## 安装与启动
使用 Python 3.11 或 3.12。在本目录运行：
```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python server.py
```
打开 http://127.0.0.1:8765 。macOS/Linux 对应解释器为 `.venv/bin/python`。安装依赖后，默认模式离线运行，分类和编排使用确定性规则。

## 模型与路演
默认使用离线规则。本机 Ollama 可设置 `MEDBRIEF_MODEL` 为已安装的模型名。需要路演接入外部模型时，按 [路演 API](docs/roadshow.md) 配置 compatible 模式并使用合成材料。前端显示当前运行模式和模型。病例 Agent 分类，编排 Agent 选页序，程序保留关键事实及执行状态。

## PPT 导出排版

工作台的「导出模板」支持中山大学附属第五医院的模板 1、2、3，以及「会议封面 + 模板 2 正文」，各有 16:9 和 4:3。导出保留原始院徽、封面及正文母版，正文按模板的内容区分页。默认预选医院模板 1（16:9），也可选通用 PPT Master 版式。

模板文件在本机读取。将原版模板保留在仓库同级的「中山大学附属第五医院PPT参考模版…」目录，或在启动前用 `MEDBRIEF_HOSPITAL_TEMPLATE_DIR` 指定模板包目录。服务按原始文件名识别两个比例。使用会议封面时，同一比例的模板 2 提供正文母版。

病例 Agent 只向模型请求事实 ID 对应的分类。编排 Agent 按 MDT、教学和疑难讨论加载不同的叙事提示，模型只返回既有页标题的排序，以及 MDT 每页的候选事实 ID。业务代码校验返回值并保留已核实的事实来源和执行状态。

编排提示和通用 SVG 版式来自固定版本的 [PPT Master 6.10.0](https://github.com/hugohe3/ppt-master/tree/bb48b2b114256ae9734f84e8ff18cb050b6d27e0/skills/ppt-master)，可在 `renderers/ppt_master_assets` 找到对应资源和 MIT 许可证。项目只读取选定的上游资源，本机导出无需额外的模型调用。

影像与检验页使用可编辑表格。默认使用内置版式。要使用医院的 16:9 PPTX 母版，在启动服务前设置模板的本机路径：

```powershell
$env:MEDBRIEF_PPTX_TEMPLATE = 'D:\templates\hospital-16x9.pptx'
.\.venv\Scripts\python server.py
```

导出使用模板的空白版式生成内容页，模板原有的示例幻灯片和封面不会出现在成稿中。

## 验收演示
1. 点“载入合成病例”，在资料卡上复核并修改预遮蔽结果。可上传文本型 PDF、UTF-8 TXT 和选定的 PNG/JPEG。图片点击两处对角在像素层覆盖身份信息。
2. 确认资料，整理病例，打开事件查看脱敏原句、文档及行号。勾选医生确认的重点指标。
3. 选择 MDT，输入讨论目的并生成。查看独立影像页、检验页、时间轴、带采样时间的趋势和末页待核实事项。
4. 追加演示护理单，重新复核、整理并编排，比较末页的执行依据。模拟病例中的方案名称和数值只用于软件测试。
5. 对话输入“把检验提前”重编，或在预览里修改标题、医生补充及上屏事实。审核后导出 PPTX。切换另两个场景可用同一病例生成不同汇报。
6. 运行 `python -m unittest discover -s tests -v`。安装依赖和运行测试使用同一环境。评分试验另需医生标注关键事实、关键事件，计入人工复核修改时间，独立评价成稿清晰度。

## 目录与上传
仅将本目录作为 Git 仓库根目录；前端在 frontend，两位 Agent 开发者分别负责 agents/case.py 与 agents/plan.py；数据处理在 backend、模型传输在 providers、PPT 导出在 renderers，HTTP 入口在 server.py。examples 只存合成数据。仓库采用文件类型和路径白名单；新增模块时同步检查 .gitignore。提交前运行 `git status --short --untracked-files=all` 核对清单。旧原型、病例、模型权重、密钥、导出文件均无需复制。多人协作约定见 [接口文档](docs/interfaces.md)。

## 当前边界
自动遮蔽属于辅助匹配，医生需检查未标注的人名、自由文本以及截图。扫描 PDF 需先本地 OCR；图片用于展示和人工遮蔽。默认规则适合带标题、日期和清晰原句的病程；自然语言理解取决于输入和本地模型。执行关联仅提示同名处置的资料依据，需医生确认。没有资料支持的过敏史、诊断、剂量、疗效和会诊意见均由医生核实。该版本面向单机汇报准备。
