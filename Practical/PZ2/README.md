# Практична робота №2 — Смарт-контракти та dApp

Автор: Максименко Марко Віталійович.
Група: ПЗПІ-23-7.
ХНУРЕ, 4 курс, спеціальність 121.
Варіант B — Escrow для оплати послуг.

## Опис

Децентралізований застосунок для безпечної оплати послуг
із блокуванням депозиту, підтвердженням виконання,
вирішенням спорів та обліком репутації.

## Архітектура

- PaymentToken — платіжний токен ERC-20.
- ServiceEscrow — управління угодами та виплатами.
- ReputationRegistry — облік репутації учасників.

## Технології

Solidity 0.8.39, Hardhat 3.25.0, Node.js 24,
OpenZeppelin 5.6.1, TypeScript, Ethers.js,
Foundry 1.10.1, Slither 0.11.6, MetaMask,
HTML, CSS, JavaScript, GitHub Actions.

## Встановлення

    npm ci --include=optional
    mkdir -p dapp/vendor
    cp node_modules/ethers/dist/ethers.min.js dapp/vendor/

## Тестування

    npx hardhat compile
    npx tsc --noEmit
    npx hardhat test
    forge coverage --report summary --report lcov \
      --no-match-coverage '(\.t\.sol$|Counter\.sol$|node_modules/)'

Результати локальної перевірки:

- 93 успішні тести, з них 88 тестів Escrow.
- Покриття рядків — 100%.
- Покриття гілок — 100%.
- Перевірено захист від несанкціонованого вирішення спорів.

## Статичний аналіз

    slither . --compile-force-framework foundry \
      --filter-paths 'node_modules|\.t\.sol|Counter\.sol'

Виявлено п'ять зауважень категорії timestamp.
Обґрунтування: docs/evidence/slither-review.md.
Примусове несумісне оновлення npm-залежностей не виконувалося.

## Оптимізація газу

Оптимізовано розміщення полів структури угоди
та лічильників репутації.

Результати вимірювань: docs/evidence/.

## Локальний запуск

Термінал 1:

    npx hardhat node

Термінал 2:

    npx hardhat --network localhost \
      --build-profile production run scripts/deploy.ts
    node scripts/serve-dapp.mjs

Адреса: http://127.0.0.1:8080

## Sepolia

Chain ID: 11155111.

| Контракт | Адреса |
|---|---|
| PaymentToken | 0x100Cf8Da138D73E0FD5d2b8f478d25aC1c8E08e3 |
| ReputationRegistry | 0xb2AD49d45521171c45643E5f45e5bdA2F2a6caff |
| ServiceEscrow | 0x6c14740F6a8E27eF763afDc9cee230A9E270315E |

Верифікація:

- [PaymentToken](https://eth-sepolia.blockscout.com/address/0x100Cf8Da138D73E0FD5d2b8f478d25aC1c8E08e3#code)
- [ReputationRegistry](https://sourcify.dev/server/v2/contract/11155111/0xb2AD49d45521171c45643E5f45e5bdA2F2a6caff)
- [ServiceEscrow](https://sourcify.dev/server/v2/contract/11155111/0x6c14740F6a8E27eF763afDc9cee230A9E270315E)

## Демонстрація

1. Підключити MetaMask.
2. Зареєструвати двох учасників.
3. Дозволити депозит і створити угоду.
4. Позначити послугу виконаною.
5. Підтвердити виконання.
6. Отримати виплату.
7. Перевірити репутацію та історію операцій.

Локальний сценарій успішно перевірено з двома акаунтами.
Виконавець отримав 100 EPT.

## Додаткові завдання

Реалізовано індексатор подій та історію операцій.
Налаштовано GitHub Actions для тестів, покриття,
аналізу Slither та публікації dApp.

Адреса публікації:
https://nuremaksymenkomarko.github.io/Blockchain/

## Безпека

Приватні ключі та файли .env не публікуються.
Проєкт призначений для навчального використання.
Результати тестування не гарантують абсолютної безпеки.
