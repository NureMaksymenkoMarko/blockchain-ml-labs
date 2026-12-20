# MLPay — ЛР №1
Максименко Марко Віталійович, ПЗПІ-23-7.
Дисципліна: «Технологія блокчейн та машинне навчання» (ТБТМН).
Тема № 37: Оплата ML-послуг за фактом використання.
Це проєктна робота, не розгорнута платіжна система. Лише тестовий ETH, жодних реальних коштів. Контракти, бекенд та UI реалізовуватимуться на ЛР2–3.

## Вміст
- docs/ — специфікація, 8 UML/ML схем і джерела діаграм, 5 макетів, 6 ADR.
- data/ — згенеровані дані, CSV gzip і погодинні агрегати.
- ml/analysis.py — відтворювана генерація, EDA, прогнозування.
- notebooks/MLPay_EDA.ipynb — ноутбук з результатами.
- results/ — графіки, метрики та навчений Ridge/HGB (joblib; завантажувати лише довірені файли).
- contracts/, backend/, frontend/, tests/ — каркас та специфікації майбутньої реалізації.

## Запуск (PowerShell)
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python ml/analysis.py
python -m unittest discover -s tests -v
python -m jupyter notebook notebooks/MLPay_EDA.ipynb
```
Не потрібно встановлювати блокчейн чи гаманець для ЛР1. Набір детермінований (seed 13). Метрики — на синтетичних даних, не обіцянка прибутку.
## GitHub
Репозиторій: https://github.com/NureMaksymenkoMarko/blockchain-ml-labs. Розпакуйте архів, відкрийте PowerShell у папці mlpay-lab1 та виконайте:
```powershell
git init -b main
git add .
git commit -m "Complete Lab 1 - MLPay system design and data analysis"
git remote add origin https://github.com/NureMaksymenkoMarko/blockchain-ml-labs.git
git push -u origin main
```
Не додавайте .env, приватні ключі чи реальні персональні дані.
