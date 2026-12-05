[app]
title = Porattam
package.name = porattam
package.domain = org.porattam
source.dir = .
source.include_exts = py,png,jpg,jpeg,wav,db,json,ttf
source.exclude_dirs = .venv,.pytest_cache,.git,tests,__pycache__,bin,.buildozer,dist,build
version = 1.2.0

# Pure-Android compatible stack (cv2 auto-falls back when absent)
requirements = python3,pygame,pillow,numpy,websockets,sqlite3,openssl,certifi

icon.filename = %(source.dir)s/assets/images/porattam_avatar_3d.png
presplash.filename = %(source.dir)s/assets/images/tap_to_start.jpg

orientation = landscape
fullscreen = 1

android.permissions = INTERNET,ACCESS_NETWORK_STATE
android.api = 33
android.minapi = 24
android.ndk = 25b
android.archs = arm64-v8a,armeabi-v7a
android.allow_backup = True

[buildozer]
log_level = 2
warn_on_root = 1
