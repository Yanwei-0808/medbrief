# 路演接入与协作

## 展示程序调用本项目
启动 server.py 后 GET /openapi.json 可导入支持 OpenAPI 3.1 的客户端。服务仅监听本机，浏览器界面同源访问。路演程序和服务可在同一台电脑运行。电脑之间通过 Git 共享代码，在各自机器上启动实例。
PowerShell 最小示例（离线模式、内置合成资料）：
```powershell
$base = 'http://127.0.0.1:8765'
$docs = Invoke-RestMethod "$base/example"
function Invoke-MedBrief($route, $payload) {
    $json = $payload | ConvertTo-Json -Depth 16
    Invoke-RestMethod "$base/api/$route" -Method Post -ContentType 'application/json; charset=utf-8' -Body ([Text.Encoding]::UTF8.GetBytes($json))
}
$facts = (Invoke-MedBrief 'extract' @{documents=$docs; reviewed=$true}).facts
$plan = Invoke-MedBrief 'plan' @{facts=$facts; scene='MDT'; purpose='术前情况讨论'}
$plan.slides | Select-Object title
```
正式导出时，把医生确认后的 plan、facts、documents 与 approved=true 传给 /api/export，以二进制保存。完整字段见 interfaces.md。人工审核由调用方界面承担。

## 本项目调用模型 API
服务端配置三种模式。rules 走本机规则，ollama 访问本机模型。compatible 使用支持 Chat Completions 和文本 JSON 输出的服务，专用于合成病例路演。请在启动服务的同一个 PowerShell 中配置：
```powershell
$env:MEDBRIEF_PROVIDER = 'compatible'
$env:MEDBRIEF_MODEL = '<服务商模型 ID>'
$env:MEDBRIEF_API_BASE = 'https://<模型服务域名>/v1'
$env:MEDBRIEF_API_KEY = [System.Net.NetworkCredential]::new('', (Read-Host 'API key' -AsSecureString)).Password
.\.venv\Scripts\python server.py
```
服务附加 /chat/completions。密钥只在服务端环境里。首页显示模式和模型，每次调整病例资料后重新确认演示资料。外部调用的 extract、plan 都需 synthetic_demo=true。该标志是操作者声明，无法自动证明资料来源。抽取调用发送句段原文和结构化候选事实；编排调用发送页标题、场景、目的、听众、重点和修改要求。图片与 PPTX 在本机处理。上游失败返回 502。恢复离线模式时将 MEDBRIEF_PROVIDER 改为 rules 并重启。

## 并行开发的依赖顺序
UI 改 frontend/index.html、style.css、app.js，HTTP 封装集中在 api.js。病例整理改 agents/case.py，编排改 agents/plan.py。两者通过 Fact.id 相连；编排只消费已抽取事实。后台协调和正式导出校验在 backend/workflow.py，服务商适配在 providers/model.py。改页面版式只动 renderers/pptx.py。拓展 HTTP 字段时同时更新 interfaces.md、openapi.json 与回归测试，尽量增加可选字段。

## 接入其他 PPT 工具
投入最低的是沿用 python-pptx，借鉴主题、版式、溢出检查。若切换到 PptxGenJS，可让新渲染器消费同一份已审核 Plan、Fact 和处理后的图片并返回 PPTX 字节，需额外管理 Node 运行时和图片传输。在合成病例上验收事实引用、原生可编辑文字和图表、分页、备注及图片脱敏。引入完整成稿 Agent 成本更高，需要约束它只引用已有事实并处理其重排、改写、重试。引用代码、模板或素材前核对各自许可。