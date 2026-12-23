# 配置要求说明

本文件列出项目运行前需要用户自行填写的敏感信息。

## 需要手动配置的文件列表

### 1. hardware/config.py

**SFTP 服务器配置** - 用于上传图片到远程服务器
```python
SERVER_IP = '***'      # 请替换为您的 SFTP 服务器 IP 地址
USERNAME = '***'       # 请替换为您的 SFTP 登录用户名
PASSWORD = '***'       # 请替换为您的 SFTP 登录密码
```

### 2. cloud/db_config.py

**MySQL 数据库配置** - 用于存储传感器数据
```python
MYSQL_USER = '***'     # 请替换为您的 MySQL 用户名
MYSQL_PASSWORD = '***' # 请替换为您的 MySQL 密码
```

## 配置步骤

1. **修改主项目配置文件**：
   - 编辑 `hardware/config.py`，填写 SFTP 服务器信息
   - 编辑 `cloud/db_config.py`，填写 MySQL 数据库信息

2. **修改版本目录配置文件**（如需使用特定版本）：
   - 根据需要使用的版本，修改对应 `versions/{version}/hardware/config.py`
   - 如果版本包含 `cloud/db_config.py`，也需要修改

## 配置示例

### hardware/config.py 示例
```python
# SFTP Configuration
SERVER_IP = '192.168.1.100'  # 您的服务器 IP
SERVER_PORT = 22
USERNAME = 'your_username'    # 您的用户名
PASSWORD = 'your_password'    # 您的密码
REMOTE_DIR = '/ShujuTp/'
```

### cloud/db_config.py 示例
```python
# MySQL 连接配置
MYSQL_HOST = 'localhost'
MYSQL_PORT = 3306
MYSQL_USER = 'your_db_user'   # 您的数据库用户名
MYSQL_PASSWORD = 'your_db_password'  # 您的数据库密码
MYSQL_DATABASE = 'smart_garden'
MYSQL_CHARSET = 'utf8mb4'
```

## 安全注意事项

1. **切勿将敏感信息提交到版本控制**
   - 建议使用环境变量或配置文件加密
   - 确保配置文件不在 Git 追踪范围内

2. **密码安全性**
   - 使用强密码（包含大小写字母、数字和特殊字符）
   - 定期更换密码
   - 不要在代码注释中包含真实密码

3. **权限控制**
   - 限制配置文件的访问权限
   - 只允许必要的用户访问敏感配置

## 敏感信息替换记录

完整的替换记录请查看：[SENSITIVE_DATA_REPLACEMENT_LOG.md](SENSITIVE_DATA_REPLACEMENT_LOG.md)
