# Розгортання
Локальна Hardhat 31337: deployments/hardhat.json містить адреси, хеші й газ справжнього локального розгортання. evidence/demo.txt містить фактичні локальні транзакції. Ці адреси не є Sepolia, локальний процес після завершення знищується.

## Sepolia — виконано 20.12.2026
Chain ID 11155111. Вихідний код усіх трьох контрактів верифіковано Etherscan. Фактичні адреси, транзакції та gasUsed у deployments/sepolia.json; журнал студента у evidence/sepolia.txt.

| Контракт | Адреса (верифікований код) | Gas used (деплой) | Транзакція |
|---|---|---:|---|
| DynamicPricing | [0xF64c9628a5470c58Ce90a7dad552b4634a1eb564](https://sepolia.etherscan.io/address/0xF64c9628a5470c58Ce90a7dad552b4634a1eb564#code) | 8485666 | [tx](https://sepolia.etherscan.io/tx/0x543b27bf53698968726dfd8f4d473956b4d62afa6c9467e793f2f2458ba521b9) |
| RevenueDistribution | [0xe4Fd34fFDf46870C36011De24645DeeaC43Bb448](https://sepolia.etherscan.io/address/0xe4Fd34fFDf46870C36011De24645DeeaC43Bb448#code) | 6672201 | [tx](https://sepolia.etherscan.io/tx/0x3f38275dffdb6dd5a4feb056140515cde99e13bce6d228b9bbe0eaec2fb3f133) |
| UsageBilling | [0xcACE6eA697Cc00AaeAD057195e0939Aaa75fD253](https://sepolia.etherscan.io/address/0xcACE6eA697Cc00AaeAD057195e0939Aaa75fD253#code) | 13094402 | [tx](https://sepolia.etherscan.io/tx/0x275df70592d7e45ce9d92a3e6fd34db9c9e8cf18c1b8cd0a51b8e4729be60d21) |

## Сценарій
- Депозит 1000 одиниць: [транзакція](https://sepolia.etherscan.io/tx/0xd10e1299a38a0b1e13d98025a20493ce10be631125efee2ada09735d21b18bef).
- Пакет із 5 квитанцій: [транзакція](https://sepolia.etherscan.io/tx/0x0d46111a9d00b6da77560bf2dec1a1dd371cbf881f4162a2d894c25288a3dd23).
- Підписане рішення оракула: [транзакція](https://sepolia.etherscan.io/tx/0xe3c27553c0e20b9c21bb0f4b7d459224c634dd98f35ea9cf0c68806895f5d79d).
- Списання зі знижкою: [транзакція](https://sepolia.etherscan.io/tx/0x5bc973e493078787af4a1c049bd3c24e14252c40c56fe0189a1cd14c001a541b).
- Отримання доходу provider A: [транзакція](https://sepolia.etherscan.io/tx/0x3dce58b7ce17f4fe45c164a2677fdd3ae5e0dc97fd0b3553d9583f5e9c6aa608).

Пакет із 5 квитанцій за 100 викликів, залишок 900 базових одиниць; нове рішення оракула на епоху 499389, тариф 1 100 000 000 000 wei (+10%), synthetic demand 150; 500 BPS (5%) за обсяг; контроль цілісності true/false; стан квитанції Settled (2); claim постачальника. Наступна ціна діє з наступної години; 30-денна лояльність показана локально.

Перший demo завершився помилкою читання рішення одразу після успішної транзакції; читання згодом підтвердило рішення. oracle.cjs тепер читає за blockTag блоку квитанції. Сценарій завершено scripts/resume-sepolia.cjs для конкретної епохи, без повторного деплою. Цей скрипт — відтворення історичного продовження, не універсальний demo. Для Etherscan нормалізовано solcLongVersion (без .Emscripten.clang); локально перевірено незмінність bytecode трьох контрактів. Використовувалися лише тестові ETH. Приватні ключі та .env не публікувати.
