# MLPay — ЛР №2
**Дисципліна:** Технологія блокчейн та машинне навчання (ТБТМН). **Студент:** Максименко Марко Віталійович, ПЗПІ-23-7. Тема №37: Оплата ML-послуг за фактом використання. Репозиторій: https://github.com/NureMaksymenkoMarko/blockchain-ml-labs.
ЛР1 зберігається у каталозі lab1/; цей каталог `lab2/` додає реалізацію. Тільки тестові ETH, не production.

## Локальний запуск (Node.js 22.13+ або 24, npm, Python 3.12 для Slither)
```powershell
npm ci
npm run compile
npm test
npm run coverage
node scripts/check-coverage.cjs
npm run gas
npm run demo
npm run integrity
```
Для статичного аналізу: `python -m pip install slither-analyzer==0.11.6`, `npx hardhat clean`, `npm run compile`, `npm run audit` (clean видаляє застарілі артефакти після coverage). Slither може повідомляти про ризики (див. docs/SECURITY.md), їх не приховано. Скрипти local hardhat автоматично створюють ізольовану мережу; gas та demo виконують своє розгортання. Для спільної локальної мережі запустіть `npx hardhat node` у першому вікні; у другому `npm run deploy -- --network localhost`, `npm run demo -- --network localhost`. Окремо seed/oracle — тільки для окремого сценарію (у demo вони включені).

## Sepolia
Не використовувати основний гаманець, реальні ETH або сторонні ключі. Створіть окремий гаманець для Sepolia, отримайте test ETH із faucet. Власні приватні ключі вводьте лише локально в .env, не надсилайте в чат/репозиторій.
```powershell
Copy-Item .env.example .env
notepad .env
node scripts/prepare-roles.cjs
```
Заповніть SEPOLIA_RPC_URL (RPC Sepolia), SEPOLIA_PRIVATE_KEY (ключ лише тестового deployer), ETHERSCAN_API_KEY (для верифікації) у локальному файлі. Генератор створює окремі ключі ролей. Перевірте баланс, фінансуйте ролі тільки тестовим ETH; скрипт поповнює до 0.01 test ETH кожну роль, яка подає транзакції (налаштування SEPOLIA_ROLE_TARGET). Потім:
```powershell
npm run deploy -- --network sepolia
npx hardhat run scripts/fund-roles.cjs --network sepolia
npm run demo -- --network sepolia
npx hardhat run scripts/verify.cjs --network sepolia
```
Розгортання та верифікацію виконано 20.12.2026. Адреси, tx та gasUsed у deployments/sepolia.json; журнал у evidence/sepolia.txt. Докладні результати та транзакції — docs/DEPLOYMENT.md. На Sepolia час не змінюється: нова ціна діє лише з наступної години, 30-денна лояльність демонструється локально. Не повторювати пропозицію oracle в одній епосі; якщо RPC або faucet недоступний, не позначати розгортання як виконане.
## Верифіковані контракти Sepolia (11155111)
| Контракт | Адреса (код) | Gas used | Деплой |
|---|---|---:|---|
| DynamicPricing | [0xF64c9628a5470c58Ce90a7dad552b4634a1eb564](https://sepolia.etherscan.io/address/0xF64c9628a5470c58Ce90a7dad552b4634a1eb564#code) | 8485666 | [tx](https://sepolia.etherscan.io/tx/0x543b27bf53698968726dfd8f4d473956b4d62afa6c9467e793f2f2458ba521b9) |
| RevenueDistribution | [0xe4Fd34fFDf46870C36011De24645DeeaC43Bb448](https://sepolia.etherscan.io/address/0xe4Fd34fFDf46870C36011De24645DeeaC43Bb448#code) | 6672201 | [tx](https://sepolia.etherscan.io/tx/0x3f38275dffdb6dd5a4feb056140515cde99e13bce6d228b9bbe0eaec2fb3f133) |
| UsageBilling | [0xcACE6eA697Cc00AaeAD057195e0939Aaa75fD253](https://sepolia.etherscan.io/address/0xcACE6eA697Cc00AaeAD057195e0939Aaa75fD253#code) | 13094402 | [tx](https://sepolia.etherscan.io/tx/0x275df70592d7e45ce9d92a3e6fd34db9c9e8cf18c1b8cd0a51b8e4729be60d21) |

Успішні [пакетне списання](https://sepolia.etherscan.io/tx/0x0d46111a9d00b6da77560bf2dec1a1dd371cbf881f4162a2d894c25288a3dd23), [рішення оракула](https://sepolia.etherscan.io/tx/0xe3c27553c0e20b9c21bb0f4b7d459224c634dd98f35ea9cf0c68806895f5d79d) і [claim](https://sepolia.etherscan.io/tx/0x3dce58b7ce17f4fe45c164a2677fdd3ae5e0dc97fd0b3553d9583f5e9c6aa608). Підтверджено 5% об’ємної знижки. 30-денна лояльність перевірена локально.

## Структура
- contracts/: UsageBilling, DynamicPricing, RevenueDistribution; bench/ — ізольована оцінка пакування.
- scripts/: деплой, наповнення, оракул, SQLite перевірка, сценарій, газ, верифікація, аналіз.
- test/: unit/integration, негативні, час, події, детермінований fuzz.
- evidence/: фактичні локальні результати та окремий журнал Sepolia.
- docs/: зміни специфікації, безпека, діаграми, інтерфейси та результати.
