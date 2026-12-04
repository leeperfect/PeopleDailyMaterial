# 公众号固定出口草稿同步

在老师的 Mac 上执行。单独同步公众号和双平台同步的公众号部分，都使用同一个固定出口。借助本机启动器，把请求经 SSH 隧道从腾讯云已有的微信白名单出口发出。

| 本机项目 | 配置 |
| --- | --- |
| 启动器 | `/Users/pf.macbookpro/Library/Application Support/WechatFixedIP/wechat-python` |
| 本地代理 | `http://127.0.0.1:18764` |
| 隧道远端 | 腾讯云上的 `127.0.0.1:8888` |
| 预期公网出口 | `193.112.28.112` |

### 1. 验证出口

```bash
cd "/Users/pf.macbookpro/PeopleDailyMaterial"
wechat_runner="/Users/pf.macbookpro/Library/Application Support/WechatFixedIP/wechat-python"
"$wechat_runner" --check
```

确认命令正常退出，并显示 `VERIFIED_EGRESS=193.112.28.112` 和 `REQUESTS_PROXY_GUARD=active`，再继续。启动器在每次执行脚本时也会验证出口。启动器或隧道不可用、校验失败、返回 `40164` 时，停止微信请求并报告故障。公众号预检、草稿列表、图片和封面上传、草稿创建及读回一律使用该启动器。禁止改用系统 `python3` 直连或调整微信白名单。启动器接受实际脚本路径和参数，自用的只读核查也应写入脚本文件后交给启动器执行。

### 2. 预检账号和草稿箱

```bash
"$wechat_runner" "$PWD/scripts/writing_workflow.py" wechat-preflight
```

确认凭据、白名单和草稿箱只读权限全部通过。凭据继续留在原有私密配置中。预检只读取草稿数量，下一步仍需查重。

### 3. 查重，再准备上传素材

- 对照成稿的 `wechat_title`，分页读取微信草稿列表（`draft/batchget`），检查每条草稿中的各篇文章。列表分页可参考 [独立 Word 终稿脚本的 `listing()`](../scripts/final_docx_wechat.py)。列表缺少完整信息时，用 [`get_draft()`](../modules/wechat_api.py) 按草稿 `media_id` 读详情。发现同题稿时，先回读核对并复用相同草稿。标题相同而内容不同、查重结果不完整时，暂停创建，保留已有稿件。
- 查重无冲突后，按已校验 HTML 中的出现顺序，把正文图片上传为微信图片链接。以实际提交的草稿正文中的图片 URL 顺序作为读回依据。正文无图且老师已确认时，跳过正文图片上传。标准 `sync-dual` 入口会处理正文图片及封面上传，无需另行上传一遍。
- 封面优先用老师确认的本篇封面。使用「左侧长图、右侧方图」横拼时，把**整张横拼原图**填入 `wechat_cover` 并作为一份永久封面素材上传，登记返回的 `thumb_media_id`。老师选择系列默认封面时，使用相应默认图和已有素材记录。

### 4. 创建草稿

标准 Markdown 工作流须先完成得到二润拉回、重点加粗、配图登记与确认。确认后的正文和配图有变化时，重新核验。只有正文确实无图且老师明确同意，才传入 `--no-figures`。现成稿缺少标准工作流记录时，先补齐对应流程或使用经确认、适配该终稿格式的专用入口，沿用本页的查重和读回步骤。

把已校验的留白禅意风小米橙 HTML 交给标准入口。仅同步公众号时运行：

```bash
"$wechat_runner" "$PWD/scripts/writing_workflow.py" sync-dual "<文章路径>" \
  --platform wechat --wechat-html "<已校验正文HTML>"
```

同时准备今日头条导入文件时，按 [双平台草稿同步操作方案](dual-platform-draft-sync.md) 执行。公众号只调用草稿创建接口 `draft/add`，记录返回的 `media_id`。禁止发布、群发或设置定时发布。命令须检查公众号结果字段 `wechat.status`。如果创建结果不明，先查草稿列表和详情，确认是否已保存，再决定是否重试。

### 5. 读回核对和后台裁图

- 用同一启动器运行读取脚本，通过 [`get_draft()`](../modules/wechat_api.py) 按 `media_id` 读取刚创建或复用的草稿。对照标题、正文文字、微信图片数量和顺序，以及封面的 `thumb_media_id`。读回不一致时，保留已创建记录并报告具体差异，避免重复建稿。
- 使用横拼封面时，由老师在公众号后台分别选取左侧长图和右侧方图，保存封面裁切。
