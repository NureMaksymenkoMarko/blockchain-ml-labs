# API (JSON, localhost 8000)
Успіх HTTP 200; 400 валідація/відхилення контрактом; 403 підпис або origin; 404 відсутні дані; 409 повтор/епоха. Тіла POST JSON, помилка {error}. Усі bigint як десяткові рядки. Лише тестова мережа.
| Метод | Шлях | Вхід / результат |
|---|---|---|
| GET | /api/config | dep, ABI, EIP-712 types, modelVersion |
| GET | /api/status?address=0x... | price,next,balance,epoch,discount,claimable,logs |
| GET | /api/metrics | модель, метрики, policy |
| GET | /api/audit | PriceUpdated з RPC: epoch, price, demand, modelVersion,inputHash, tx,block |
| GET | /api/decision?epoch=N | прогноз, 90% номінальний інтервал, ознаки, фактори, хеш |
| GET | /api/blob?hash=0x... | hash, body |
| GET | /api/tx?hash=0x... | receipt: status,block,from,to,gasUsed |
| POST | /api/integrity | {hash,body} -> {valid} |
| POST | /api/quote | {client,units} -> {r,ss} (підпис сервісу) |
| POST | /api/settle | {items:[{r,ss,cs}]} -> {tx,block}; обов'язковий підпис клієнта |
| POST | /api/oracle | {epoch,scenario,signature}; підпис admin "MLPay oracle <pricing address> <epoch> <scenario>" -> chain,details,replayed |
| POST | /api/advance | {days:0 або 30,signature}; admin "MLPay advance <pricing address> <currentEpoch> <days>"; виключно навчальна перемотка часу |
| POST | /rpc | JSON-RPC Hardhat, локальний тестовий гаманець; не production |
MetaMask підписує депозит/claim напряму, квитанцію EIP-712 і запит оракула повідомленням; роль перевіряється сервісом і контрактом. Однопроцесна черга серіалізує RPC writes; job key = pricing address + epoch, унікальна транзакція зберігається до відправлення. Повторна відправка того самого raw tx, повторний запит не змінює стан, on-chain duplicate guard. RPC reads з retry 3; підписаний raw tx не є приватним ключем, але база не публікується. На production потрібен захищений RPC, аутентифікація, distributed locking, KMS, durable chain indexer та реальний feed.
