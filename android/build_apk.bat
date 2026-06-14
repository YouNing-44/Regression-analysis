@echo off
set "JAVA_HOME=C:\Program Files\Eclipse Adoptium\jdk-17.0.19.10-hotspot"
set "PATH=%JAVA_HOME%\bin;%PATH%"
echo JAVA_HOME is set to %JAVA_HOME%
set GRADLE_BIN="C:\Users\YouNing\.gradle\wrapper\dists\gradle-9.1.0-bin\aamdn2hc2eb2i9oolxqnyt10k\gradle-9.1.0\bin\gradle.bat"
echo Using Gradle from %GRADLE_BIN%
call %GRADLE_BIN% assembleDebug
if %ERRORLEVEL% EQU 0 (
    echo Build successful! Copying APK...
    copy /y app\build\outputs\apk\debug\app-debug.apk ..\dist\LinearRegressionApp_Android.apk
) else (
    echo Build failed with error level %ERRORLEVEL%
)
