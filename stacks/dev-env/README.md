# Dev Environment Stack (Docker Compose)

Stack database lokal terisolasi untuk Arch Linux, semua port terikat hanya ke `127.0.0.1` agar aman, dengan volume persisten dan helper CLI `devenv`.

## Layanan & Port

| Layanan | Image | Port Lokal | User | Database Default | Hostname Antar Container |
| --- | --- | --- | --- | --- | --- |
| **PostgreSQL 18** | `postgres:18-alpine` | `127.0.0.1:5432` | `dev` | `devdb` | `postgres` |
| **MySQL 8.4 LTS** | `mysql:8.4` | `127.0.0.1:3306` | `dev` (atau `root`) | `devdb` | `mysql` |
| **SQL Server 2022** | `mcr.microsoft.com/mssql/server:2022-latest` | `127.0.0.1:1433` | `sa` | `master` | `sqlserver` |
| **Redis 7** | `redis:7-alpine` | `127.0.0.1:6379` | — (auth via password) | `0` | `redis` |
| **MongoDB 8** | `mongo:8` | `127.0.0.1:27017` | `dev` | `devdb` | `mongo` |
| **Adminer Web UI** | `adminer:latest` | `http://127.0.0.1:8080` | — | — | `adminer` |
| **Mailpit (SMTP)** | `axllent/mailpit:latest` | `127.0.0.1:1025` (SMTP) / `http://127.0.0.1:8025` (UI) | — | — | `mailpit` |

Kredensial lokal tersimpan di `~/Projects/dev-env/.env` (permission `600`, di-ignore git).

## Perintah Cepat (`devenv`)

```bash
# Jalankan semua layanan atau sebagian saja (hemat RAM)
devenv up
devenv up postgres mysql adminer
devenv up sqlserver

# Cek status, health, dan penggunaan RAM
devenv status

# Lihat info koneksi (tanpa mencetak password) / lihat kredensial lengkap
devenv info
devenv creds

# Hentikan sementara / matikan container (data volume tetap tersimpan)
devenv stop sqlserver
devenv down

# Masuk ke CLI database
devenv psql
devenv mysql
devenv sqlcmd
devenv redis
devenv mongosh

# Lihat log
devenv logs sqlserver
```

## Koneksi via Web UI (Adminer)

Buka `http://127.0.0.1:8080`, lalu gunakan **Docker Hostname** sebagai field *Server*:
- **PostgreSQL**: System `PostgreSQL`, Server `postgres`, Username `dev`, Database `devdb`
- **MySQL**: System `MySQL`, Server `mysql`, Username `dev`, Database `devdb`
- **SQL Server**: System `MS SQL`, Server `sqlserver`, Username `sa`, Database `master`
- **MongoDB**: System `MongoDB`, Server `mongo`, Username `dev`, Database `devdb`

## Koneksi via DBeaver

Gunakan host `127.0.0.1` dan port sesuai tabel di atas. Password bisa dilihat dengan `devenv creds`.
- Untuk **SQL Server**, jika muncul error sertifikat TLS self-signed, aktifkan `trustServerCertificate=true` di *Driver Properties*.
- Untuk **MySQL 8.4**, jika muncul error public key retrieval, aktifkan `allowPublicKeyRetrieval=true` di *Driver Properties*.

## Catatan Arch Linux

- Service native `postgresql.service` sengaja dibiarkan `disabled` agar tidak bentrok dengan port `5432` milik container `dev-postgres`.
- Semua container diset `restart: "no"` agar tidak otomatis memakan RAM saat boot (terutama SQL Server yang membutuhkan ~1.5–2 GB RAM).
- Jika membutuhkan ekstensi database PHP native (`pdo_mysql`, `mysqli`, `pdo_pgsql`, `pgsql`, `pdo_sqlite`, `sqlite3`):
  1. Install yang belum ada: `sudo pacman -S --needed php-pgsql php-sqlite`
  2. Uncomment baris `extension=mysqli`, `extension=pdo_mysql`, `extension=pgsql`, `extension=pdo_pgsql`, `extension=sqlite3`, `extension=pdo_sqlite` di `/etc/php/php.ini`.
