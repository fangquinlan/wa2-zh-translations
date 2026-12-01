# 《白色相簿2》简体中文译文与定位表

这份资料供移植汉化、查找台词和核对字幕使用，内容含全作剧透。可以拿自己的日文剧本或旧中文导出稿来找新译，也可以从兼容的本地 `script.pak` 生成双语引擎可读的剧本文件。

## 收录范围

| 内容 | 位置 | 定位方式 |
| --- | --- | --- |
| 序章、终章、尾声及本篇收录的短篇 | `scripts/main/` | 182 份剧本，116,988 条对白、旁白、选项和姓名等可显示文本 |
| 独立版短篇后日谈 | `scripts/mini/` | 9 份剧本，2,761 条 |
| 特别篇、电子小说及特典入口的后日谈等 | `scripts/special/` | 49 份剧本，8,876 条 |
| 广播剧、歌词、独立语音及音效字幕 | `subtitles/` | 75 条原轨上的 2,610 条字幕，提供可直接加载的 SRT |
| 序章开头和结尾的影片独白 | `subtitles/main/movie/` | 4 个影片资源号，每个 8 条字幕，分别使用对应剪辑的时间轴 |
| 菜单、标题、曲名、署名和按钮提示等 | `interface/labels.jsonl` | 163 项，按控件、资源名、图集行或事件时间定位 |

三套入口分别计数。同一作品从本篇或特典进入时可能用到不同的脚本，移植时请保留 `edition`。`index.json` 可按线路、场景和版本查找。索引还标出 184 份双语栏完全相同、没有独立中文译稿的脚本，标记为 `rows: 0`。全包计数包括角色姓名和重复台词。

## 从一句台词找到新译

解压发布包，在含本说明的目录打开终端。下面的 `py` 是 Windows 的 Python 启动器，在 macOS 或 Linux 上可换成 `python3`。工具使用 Python 3.9 或以上版本的标准库。

手头只有一句台词时，`find` 会返回匹配的入口、脚本、索引与新译。请给完整一句，包含原有的引号。日文相同、场景不同的结果会分别列出。

```shell
py tools/locate.py find --language ja --text "とうとう、降ってきた。"
```

也可以查旧中文。下例会找到序章开场的场景 `1001`。

```shell
py tools/locate.py find --edition main --language zh --text "终于，还是下起来了。"
```

## 整场匹配，保留自己版本的行号

按剧情顺序把本地日文存成 UTF-8 JSONL，每行形如 `{"i":"你的行号","ja":"日文原句"}`。旧中文使用 `zh` 字段及 `--language zh`。也支持 UTF-8 JSON 字符串数组、带 `ja` 或 `zh` 数组的 JSON 对象，以及原游戏解包后按英文逗号分槽的 `.txt`。`.txt` 默认按 CP932 解码，其他编码可用 `--encoding` 指定。

```shell
py tools/locate.py match --edition main --scene 1001 --input local.jsonl --output matched.jsonl
```

输出中的 `target` 始终是输入文件里的编号，`source` 是本库原索引。可以按 `target` 把 `zh` 写回自己的工程。工具只写新文件。

| `status` | 如何使用 |
| --- | --- |
| `exact` | 整份日文文本槽序列通过 SHA-256 校验，可逐槽回填 |
| `unique` | 该句的文本指纹在本场景唯一 |
| `context` | 同文出现多次，按相邻句指纹定位到单一位置 |
| `same_translation` | 单句位置仍有多个可能，但所有候选的中文完全相同，可共用译文 |
| `ambiguous` | 候选译文不同，输出候选索引供核对，留空译文 |
| `unmatched` | 未找到相同原句或旧译指纹，保留自己版本的文字供核对 |

`ja_key` 是日文的 SHA-256 指纹，`old_zh_key` 是有回填底稿时的旧中文指纹。两者都先做 Unicode NFKC 规范化，去掉文本中的字面 `\n` 和空白，再对 UTF-8 字节求摘要。移动行号、全半角差异和排版换行通常不影响匹配。增删台词可能使重复句失去上下文依据，改写措辞也会改变指纹。剧本行中的 `\n`、`\k`、`<R…|…>` 等显示标记按游戏现译保留。

## 从自己的日文 `script.pak` 生成可加载剧本

如果使用带 `SubtitleEngine` 的兼容 Windows 双语版，可从自己的日文资源生成 `字幕引擎` 所用的 UTF-8 JSON。先生成到一个尚不存在的目录。下面以本篇为例。

```shell
py tools/locate.py overlay --edition main --archive "D:\Games\WA2\GameData\script.pak" --output out-main
```

| 入口 | `--edition` | 相对 `GameData` 的日文档案 | 将生成的 JSON 复制到 |
| --- | --- | --- | --- |
| 本篇 | `main` | `script.pak` | `字幕引擎/main/` |
| 独立短篇后日谈 | `mini` | `ExtraContents/MiniAfterStory/script.pak` | `字幕引擎/mini/` |
| 特典 | `special` | `ExtraContents/SpecialContents/script.pak` | `字幕引擎/special/` |

在游戏关闭时，先备份目标目录中已有的同名 JSON，再复制生成的文件。目录中的其他文件继续保留。工具逐场核对 `.bnr` 字节码和 `.txt` 原始字节的 SHA-256，整套校验通过才交付输出目录。日文从使用者自己的档案读取。其他引擎可用 `match` 的输出接入自己的文本格式；版本指纹不合时也可以走这条路径。

## 影音字幕

`subtitles/index.json` 列出原轨文件名或影片资源号、入口、类型和对应 SRT。将 SRT 加载为同一原轨的外部字幕即可按时间播放。例如 `bgm_084_b.zh-Hans.srt` 对应特典广播剧的演后谈。广播剧对白和歌词有时共用一条音轨，两种字幕分别放在 `voiceDrama` 和 `song` 下。自行剪辑、拼轨或重编码时，请以各原轨的零点对齐。

## 底本与署名

校对以 B 站 UP 主「挽歌不再堕落」提供的中日双语游戏版本为底本。该版本开场署名有「澄空学园」「CK-GAL中文化小组」。本库整理的是这份底本上的中文现译，含沿用译句及后续校订。游戏、剧情及既有译文的署名归各自作者。
