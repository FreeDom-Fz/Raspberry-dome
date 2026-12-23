# MySQL 数据库迁移配置指南

本指南将帮助您从 SQLite 数据库迁移到 MySQL 数据库。

## 第一步：安装 MySQL 服务器

### Windows 系统

1. 下载 MySQL Community Server:
   https://dev.mysql.com/downloads/mysql/

2. 运行安装程序，使用默认设置

3. 设置 root 用户密码（请记住这个密码！）

4. 完成安装后，启动 MySQL 服务

### Linux 系统 (Ubuntu/Debian)

```bash
sudo apt update
sudo apt install mysql-server
sudo mysql_secure_installation
```

### Linux 系统 (CentOS/RHEL)

```bash
sudo yum install mysql-server
sudo systemctl start mysqld
sudo mysql_secure_installation
```

## 第二步：创建数据库和用户

启动 MySQL 命令行：

```bash
# Windows
mysql -u root -p

# Linux
sudo mysql -u root -p
```

在 MySQL 命令行中执行以下命令：

```sql
-- 创建数据库
CREATE DATABASE smart_garden CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- 创建用户（可选，如果使用 root 用户可跳过）
CREATE USER 'garden_user'@'localhost' IDENTIFIED BY 'your_password';

-- 授权
GRANT ALL PRIVILEGES ON smart_garden.* TO 'garden_user'@'localhost';
FLUSH PRIVILEGES;

-- 退出
EXIT;
```

## 第三步：配置数据库连接

编辑 `db_config.py` 文件，根据您的 MySQL 配置修改以下内容：

```python
MYSQL_HOST = 'localhost'        # MySQL 服务器地址
MYSQL_PORT = 3306              # MySQL 端口
MYSQL_USER = 'root'            # MySQL 用户名
MYSQL_PASSWORD = 'your_password'  # MySQL 密码（必须修改！）
MYSQL_DATABASE = 'smart_garden'  # 数据库名称
MYSQL_CHARSET = 'utf8mb4'      # 字符编码
```

**重要提示**：请务必修改 `MYSQL_PASSWORD` 为您实际的 MySQL 密码！

## 第四步：安装 Python 依赖

在服务器目录下运行：

```bash
pip install -r requirements.txt
```

或者单独安装：

```bash
pip install Flask PyMySQL paho-mqtt requests
```

## 第五步：初始化数据库

运行 `db_helper.py` 来初始化数据库表：

```bash
python db_helper.py
```

如果看到 `✅ 数据库 'smart_garden' 初始化成功` 表示成功！

## 第六步：启动应用程序

### 启动 MQTT 数据接收服务 (CheShi.py)

```bash
python CheShi.py
```

### 启动 Flask API 服务 (app.py)

```bash
python app.py
```

## 迁移旧数据（可选）

如果需要从 SQLite 迁移旧数据，可以使用以下方法：

### 方法一：手动导出导入

1. 从 SQLite 导出数据为 CSV
2. 导入到 MySQL

### 方法二：编写迁移脚本

创建一个临时脚本来连接两个数据库并迁移数据。

## 常见问题

### Q: 连接 MySQL 失败怎么办？

A: 检查以下几点：
1. MySQL 服务是否正在运行
2. 用户名和密码是否正确
3. 端口 3306 是否被防火墙阻止
4. 确认 `db_config.py` 中的配置正确

### Q: 中文显示乱码？

A: 确保使用了 `utf8mb4` 字符集，在 `db_config.py` 中设置：

```python
MYSQL_CHARSET = 'utf8mb4'
```

### Q: 如何查看数据库中的数据？

```bash
mysql -u root -p smart_garden

-- 在 MySQL 中查看数据
SELECT * FROM record ORDER BY id DESC LIMIT 10;
```

## 文件说明

- `db_config.py` - MySQL 数据库配置文件
- `db_helper.py` - 数据库连接和初始化工具
- `CheShi.py` - MQTT 数据接收和处理服务（已适配 MySQL）
- `app.py` - Flask API 服务（已适配 MySQL）
- `requirements.txt` - Python 依赖包列表

## API 接口

所有 API 接口保持不变：

- `GET /api/hello` - 获取最新一条数据
- `GET /api/Sensor/last7days` - 获取最近7天传感器数据
- `GET /api/Sensor/today` - 获取当天传感器数据
- `GET /api/images/last7days` - 获取最近7天图片数据
- `POST /api/andout` - 控制拍照
- `POST /api/control/fan` - 控制风扇
- `POST /api/control/pump` - 控制水泵
- `POST /api/cheshi` - 测试接口