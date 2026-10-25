@echo off
chcp 65001 >nul
echo ===========================================================================
echo   RAFAEL OS v20.0 // TUNEL PUBLICO HTTPS PARA USAR NO WI-FI DA FACULDADE
echo   Copie o link https://....lhr.life abaixo e abra no Chrome do seu celular!
echo ===========================================================================
ssh -R 80:localhost:8080 nokey@localhost.run
pause
