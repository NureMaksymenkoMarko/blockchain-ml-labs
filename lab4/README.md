# MLPay ЛР4 — експериментальний стенд
Працює з існуючими lab1, lab2, lab3. Не змінює Solidity або код попередніх робіт.
## Локальні експерименти
WSL, з кореня репозиторію; активувати Python 3.12 зі встановленими вимогами lab3, npm ci у lab2.
```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python lab4/scripts/ml.py
node lab4/scripts/local-chain.cjs
export PYTHON=python
node lab3/start.cjs
# окремий термінал, корінь репозиторію
export PYTHON=python
node lab4/scripts/api-bench.cjs
```
Для API вимагається чистий локальний стенд Hardhat; не запускати на реальному сервісі.
## Sepolia
Використовує існуючі контракти та незалежні ролі ЛР2. У WSL в каталозі ~/mlpay-lab2 вже є локальний .env (не копіювати й не публікувати). Вказати шлях, якщо інший.
```bash
MLPAY_LAB2="$HOME/mlpay-lab2" node lab4/scripts/sepolia.cjs
CONFIRM_SEPOLIA_TEST=YES MLPAY_LAB2="$HOME/mlpay-lab2" node lab4/scripts/sepolia.cjs
```
30 реальних транзакцій *лише Sepolia testnet*: 10 deposit, 10 settle, 10 claim. Метрика від відправлення до 1 підтвердження, не фінальність. Результат зберігається інкрементально, з хешами, gas і часом. Не запускати повторно за наявного results/sepolia.json; якщо помилка, зберегти частковий файл і перевірити receipt. Приватні ключі не виводяться. Не використовувати mainnet.

## Підсумок
Експерименти завершено: 30 підтверджених Sepolia-транзакцій, 75 локальних вимірювань, 40 негативних контрактних тестів, 100 валідних рішень оракула, 5 повторів реконструкції аудиту, 100 послідовних HTTP quote й 20 хвиль конкурентних запитів, моделі та bootstrap, 10 перевірок відмов. JSON у results/ — сирі вимірювання; charts/ — графіки, відтворювані scripts/charts.py. NFR07 частково перевірено: реконструкція 30 подій, але не перезапуск окремого індексатора.
```bash
# після завершення іншого локального сервера:
PYTHON=python bash lab4/scripts/run-failure.sh
python lab4/scripts/charts.py
```
Перевірка відмов працює з тимчасовою копією lab3, не видаляє оригінальні файли. Тестує відсутність файлу моделі й конкретного BLOB, не повну відмову зовнішнього сховища. Не запускати за зайнятих портів 8000/8545.

## Архітектура
lab1: дані та специфікація; lab2: DynamicPricing, UsageBilling, RevenueDistribution, EIP-712, тестування та Sepolia; lab3: Python ML, Node API, SQLite для позаланцюгових даних, локальний UI; lab4: стенди та вимірювання. Вебстенд: `PYTHON=python node lab3/start.cjs`, http://127.0.0.1:8000. Демонстрація: docs/DEMO.md. Перед публікацією не додавати .env, .runtime, node_modules або ключі.
