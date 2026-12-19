[app]
title = MyBudget
package.name = mybudget
package.domain = com.mybudget
source.dir = .
source.include_exts = py,png,jpg,jpeg,atlas,kv,ttf,otf
source.exclude_dirs = tests,bin,.git,.github,.pytest_cache,__pycache__,.buildozer,build,dist,venv,.venv
source.exclude_patterns = *.pyc,*.pyo,*.db,*.sqlite,*.sqlite3,*.apk,*.aab,*.log
version = 1.0.0
requirements = python3,kivy==2.3.1,kivymd==1.2.0,pillow,plyer,pyjnius,openssl
presplash.filename = %(source.dir)s/assets/presplash.png
icon.filename = %(source.dir)s/assets/icon.png
orientation = portrait
fullscreen = 0
android.copy_libs = 1
android.api = 33
android.minapi = 24
android.ndk = 25b
android.ndk_api = 24
android.archs = arm64-v8a, armeabi-v7a
android.accept_sdk_license = True
android.permissions = POST_NOTIFICATIONS,WRITE_EXTERNAL_STORAGE,READ_EXTERNAL_STORAGE

[buildozer]
log_level = 2
warn_on_root = 1
