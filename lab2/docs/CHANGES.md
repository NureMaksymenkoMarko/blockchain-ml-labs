# Зміни проти ЛР1
| Було | Стало | Чому |
|---|---|---|
| Ролі AccessControl, admin мультисиг у майбутньому | immutable admin, явні setRelayer/setSigner; окрема адреса oracle та attestor | мінімальна прозора модель; мультисиг поза ЛР2 |
| Квитанція: детальний позаланцюговий FSM | он-ланцюговий None → Registered → Settled або Expired, registerReceipt/expireReceipt; batch може зареєструвати й оплатити атомарно | перевірюваний автомат і фінальні стани |
| proposePrice(epoch,price,modelHash) | proposePrice(epoch,price,demand,modelVersion,inputHash,signature), signed domain oracleEpoch; setOracle(oracle,attestor) | повна історія рішення й додатковий підпис |
| Незмінні зв'язки | Pricing/Revenue bindBilling разово; Billing immutable refs | вирішення циклічної залежності при deployment |
| PostgreSQL | SQLite (Node built-in) для байтів даних та Keccak-256 | локальна відтворюваність; PostgreSQL для ЛР3 |
| allocate на квитанцію | одна сума на batch, BPS на агрегат | зменшення газу; округлення агрегату може відрізнятися на кілька wei |
| Підписання клієнтом й сервісом | EIP-712, canonical ECDSA; глобальна signerEpoch | захист replay та ротація; зареєстровані старі квитанції не перепідписуються під тим самим id, нова id тільки після відмови старої; сервер має не дублювати фактичний виклик |
| Цінова оптимізація ML | test stub з 150 і +10%, історичні checkpoints; fixed порівняння однієї одиниці | справжня модель й політика у наступній ЛР |
