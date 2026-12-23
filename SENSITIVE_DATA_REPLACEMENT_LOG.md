# 敏感信息处理记录

> 本文件只记录「哪些位置曾经出现敏感信息、现在以什么形式存在」，**不再保存任何原始值**。
> 历史版本里出现过的真实值请到代码托管平台的提交历史之外查找，不要回填到这里。

## 一、主项目目录

| 文件 | 字段 | 当前状态 |
| --- | --- | --- |
| `hardware/config.py` | `SERVER_IP` | 已改为 `'***'`，运行时从 `SFTP_HOST` 读取 |
| `hardware/config.py` | `USERNAME` | 已改为 `'***'`，运行时从 `SFTP_USER` 读取 |
| `hardware/config.py` | `PASSWORD` | 已改为 `'***'`，运行时从 `SFTP_PASSWORD` 读取 |
| `cloud/db_config.py` | `MYSQL_USER` | 已改为 `'***'`，运行时从 `MYSQL_USER` 读取 |
| `cloud/db_config.py` | `MYSQL_PASSWORD` | 已改为 `'***'`，运行时从 `MYSQL_PASSWORD` 读取 |

## 二、版本目录 `versions/`

v0.1.0 → v2.2.0 共 12 个版本，每个版本都带一份 `hardware/config.py`（SFTP 三项），自 v2.0.1 起额外带 `cloud/db_config.py`（MySQL 两项）。已全部替换为 `'***'`。

## 三、必须同时做的事

只替换文件内容 **不等于** 安全：

1. 原值仍存在于往前的提交历史中，任何能读本仓库的人都能翻到。
2. 因此真正的处置是 **更换密码/密钥**，而不是仅仅改文件。
3. 若本仓库任何历史版本曾以公开形式存在（公开仓库、镜像、对外分发的压缩包），一律按已泄露处理。

## 四、以后新增配置项的做法

- 真实值只放本地环境变量或 `.env`（已在 `.gitignore` 中排除）。
- 仓库里只提交 `config.example.py` 这类占位文件。
- 提交前自查：`git diff --cached | findstr /i "password key token secret"`
