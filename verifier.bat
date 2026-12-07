@echo off
echo === Verification de la configuration ===
python manage.py check || exit /b 1
echo === Migrations a jour ? ===
python manage.py makemigrations --check --dry-run || exit /b 1
echo === Tests automatiques ===
python manage.py test || exit /b 1
echo.
echo TOUT EST VERT : vous pouvez committer.