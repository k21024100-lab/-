[app]
title = KAM Vault
package.name = kamvault
package.domain = org.kam
source.dir = .
source.include_exts = py,png,jpg
version = 0.1
requirements = python3,kivy,pyjnius,arabic-reshaper
orientation = portrait
fullscreen = 1
android.permissions = READ_EXTERNAL_STORAGE,WRITE_EXTERNAL_STORAGE,READ_MEDIA_IMAGES,READ_MEDIA_VIDEO,MANAGE_EXTERNAL_STORAGE
android.api = 33
android.minapi = 24
android.archs = arm64-v8a, armeabi-v7a

[buildozer]
log_level = 2
android.build_tools_version = 35.0.0
icon.filename = %(source.dir)s/Screenshot_٢٠٢٦١٢١٨-٠٣١٦٢٣.jpg
