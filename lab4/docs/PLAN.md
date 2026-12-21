# План до експериментів — MLPay ЛР4
Одна машина, локальний Hardhat, Node 24, Python 3.12; всі часи wall-clock monotonic. Не змішувати локальні та Sepolia вимірювання. Реальні кошти не використовуються.
|Гіпотеза|Метрика|Метод|Повтори|Критерій|
|---|---|---|---|---|
|H1 локальне включення швидше за Sepolia|ms від submit до receipt 1 confirmation|30 tx: 10 deposit, 10 settle(1), 10 claim; Sepolia існуючий deployment|10 на операцію/мережу|p95 ≤60 s Sepolia NFR02; окремо не фінальність|
|H2 batch амортизує gas|gas/receipt, gas/tx|розміри 1,5,10,20,50 зі схожим станом, історія 0/30/100/300 записів|5 на розмір/стан|batch20 дешевший за 20 single NFR06|
|H3 API витримує 10/50/100/150 конкурентів|p50/p95, req/s, failures|реальні HTTP quote з підписом сервісу й RPC; Azure/Internet не моделюється; 100 sequential requests окремо|5 хвиль на рівень, 100 seq|p95 ≤500 ms NFR01; визначити bottleneck|
|H4 повний сценарій дорожчий за SQLite|ms за компонентами, gas|клієнт депозит, quote+підписи+settle 5, прогноз/запис, claim; централізовано ті самі правила і ML, SQLite|5 повних незалежних запусків|порівняти без обіцянки переваги|
|H5 HGB перевершує naive|paired delta MAE, WAPE, CI|399 untouched test, moving-block bootstrap 24h, 1000 повторів; Ridge і HGB|1000 bootstrap|WAPE≤20% і нижча naive; CI delta >0|
|H6 noise/shift погіршують якість|MAE, WAPE, порушення ціни|0,5,10,20% шум лагів, 5 seed; зсув лагів 1/3/6h; adversarial high lag + clipping до train quantiles|5 на рівень|чесно виміряти; 0 порушень контракту|
|H7 більше даних може покращити прогноз|test MAE|25/50/75/100% train, наперед визначені HGB/Ridge, 5 seed; фінальна тестова ділянка стала|5|опис кривої без підбору за test|
|H8 захист від повтору та фальсифікації|прийняті атаки|20 negative EIP-712 receipts, 100 bounded oracle price decisions, role/forged oracle/step, tamper, invalid API; 5 repetition each class|≥5|0 acceptance forged; 0 price bounds violations; 0 negative balances|
|H9 відновлення|повнота/с, статус|restart oracle/API, SQLite storage failure (ізольована копія), rejected tx; 30 on-chain events, read back via RPC/index audit|5|NFR07 100%/≤60s; якщо функціональність відсутня — не виконано|
