# ADR 06-settlement: Виведення і розподіл

Статус: запропоновано для ЛР2.

**Контекст:** Виведення і розподіл.

**Варіанти:** Push payments, pull payments, миттєве withdrawal.

**Рішення:** Pull claim і відкладене withdrawal; checks-effects-interactions.

**Наслідки:** Менший ризик reentrancy; затримка і потрібний облік залишкового ризику.
