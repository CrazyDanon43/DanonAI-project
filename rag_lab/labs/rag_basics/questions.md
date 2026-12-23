# Контрольные вопросы по загруженным материалам / Control Questions Based on the Loaded Materials

## Часть 1: Вопросы с известными ответами (на основе загруженных документов)
## Part 1: Questions with Known Answers (Based on the Loaded Documents)

---

### По текстам о кампусе Книту / On the Knytu Campus Texts

**Вопрос 1.** В каком здании кампуса Книту находится специализированная комната с компьютером?

**Ответ:** В Красном здании Книту.

**Question 1.** In which building of the Knytu campus is the specialized room with a computer located?

**Answer:** In the Red Building of Knytu.

---

**Вопрос 2.** Что продают в столовой Книту, что является местной кулинарной особенностью?

**Ответ:** Пряник.

**Question 2.** What is sold in the Knytu canteen that is a local culinary feature?

**Answer:** A gingerbread cookie.

---

**Вопрос 3.** Как называется магазин, расположенный в корпусе Б Книту?

**Ответ:** Магазин «Трафик».

**Question 3.** What is the name of the store located in Building B of Knytu?

**Answer:** The "Traffic" store.

---

**Вопрос 4.** Какие товары можно приобрести в магазине «Трафик»?

**Ответ:** Канцелярские товары, напитки и перекусы (снеки).

**Question 4.** What goods can be purchased in the "Traffic" store?

**Answer:** Stationery, drinks, and snacks.

---

### По тексту о классификации ОС / On the OS Classification Text

**Вопрос 5.** На какие два класса делятся ОС по числу одновременно выполняемых задач?

**Ответ:** На многозадачные (Unix, OS/2, Windows) и однозадачные (например, MS-DOS).

**Question 5.** Into what two classes are OSes divided by the number of simultaneously executed tasks?

**Answer:** Into multitasking (Unix, OS/2, Windows) and single-tasking (for example, MS-DOS).

---

**Вопрос 6.** Как называется многозадачный режим, воплощающий идею разделения времени?

**Ответ:** Вытесняющий (preemptive).

**Question 6.** What is the multitasking mode that embodies the idea of time sharing called?

**Answer:** Preemptive.

---

**Вопрос 7.** На какие две группы делятся многопроцессорные ОС?

**Ответ:** На симметричные и асимметричные.

**Question 7.** Into what two groups are multiprocessor OSes divided?

**Answer:** Into symmetric and asymmetric.

---

**Вопрос 8.** Чем характеризуются системы реального времени?

**Ответ:** Предельно допустимым временем реакции на внешнее событие, в течение которого должна быть выполнена программа, управляющая объектом.

**Question 8.** What characterizes real-time systems?

**Answer:** The maximum permissible reaction time to an external event, during which the program controlling the object must be executed.

---

**Вопрос 9.** Какое наиболее существенное отличие многопользовательских ОС от однопользовательских?

**Ответ:** Наличие механизмов защиты персональных данных каждого пользователя.

**Question 9.** What is the most significant difference between multi-user and single-user OSes?

**Answer:** The presence of mechanisms for protecting each user's personal data.

---

**Вопрос 10.** Почему MS-DOS традиционно считается однозадачной, несмотря на возможность запуска дочерней задачи?

**Ответ:** Из-за отсутствия защитных механизмов и коммуникационных возможностей.

**Question 10.** Why is MS-DOS traditionally considered single-tasking, despite the possibility of launching a child task?

**Answer:** Because of the absence of protection mechanisms and communication capabilities.

---

### По тексту о мапах и указателях в Go / On the Go Maps and Pointers Text

**Вопрос 11.** Какой метод адресации использовался в мапах Go до версии 1.24?

**Ответ:** Метод закрытой адресации (closed addressing) — по значению хеш-функции хранится слайс с ключами.

**Question 11.** What addressing method was used in Go maps before version 1.24?

**Answer:** The closed addressing method — at the value of the hash function, a slice with keys is stored.

---

**Вопрос 12.** Какой метод адресации стал использоваться в мапах Go 1.24?

**Ответ:** Метод открытой адресации (Swiss table).

**Question 12.** What addressing method began to be used in Go 1.24 maps?

**Answer:** The open addressing method (Swiss table).

---

**Вопрос 13.** Сколько байт весит указатель и где он хранится?

**Ответ:** 8 байт, хранится на стэке.

**Question 13.** How many bytes does a pointer weigh and where is it stored?

**Answer:** 8 bytes, stored on the stack.

---

**Вопрос 14.** Какие встроенные типы Go являются «толстыми» указателями?

**Ответ:** Slice, string, interface.

**Question 14.** Which built-in Go types are "fat" pointers?

**Answer:** Slice, string, interface.

---

**Вопрос 15.** Что произойдёт при разыменовании указателя на указатель (`*pp`)?

**Ответ:** Мы получим значение первого указателя (адрес, а не значение).

**Question 15.** What happens when dereferencing a pointer to a pointer (`*pp`)?

**Answer:** We get the value of the first pointer (an address, not a value).

---

**Вопрос 16.** Какие встроенные типы Go являются обычными указателями?

**Ответ:** Pointer, map, channel, function.

**Question 16.** Which built-in Go types are regular pointers?

**Answer:** Pointer, map, channel, function.

---

**Вопрос 17.** Почему мапу, переданную в функцию, можно изменить внутри функции, и она изменится снаружи?

**Ответ:** Потому что мапа по сути является указателем, и при обращении к ней для добавления значения оператор * опускается по умолчанию.

**Question 17.** Why can a map passed to a function be modified inside the function and it will change outside?

**Answer:** Because a map is essentially a pointer, and when accessing it to add a value, the * operator is omitted by default.

---

## Часть 2: Вопросы, ответов на которые нет в загруженных документах
## Part 2: Questions Whose Answers Are Not in the Loaded Documents

---

**Вопрос 18.** Какие ещё схемы классификации операционных систем существуют, помимо рассмотренных в лекции (по реализации многозадачности, поддержке многопользовательского режима, многопроцессорной обработке и системам реального времени)?

**Ответ:** В документах не указано. (Возможные направления: по типу интерфейса, по способу загрузки, по назначению, по мобильности и т.д.)

**Question 18.** What other schemes for classifying operating systems exist besides those considered in the lecture (by multitasking implementation, multi-user support, multiprocessor processing, and real-time systems)?

**Answer:** Not specified in the documents. (Possible directions: by interface type, by boot method, by purpose, by mobility, etc.)

---

**Вопрос 19.** Какой конкретно алгоритм используется для вычисления адреса при коллизии в методе открытой адресации (Swiss table) в Go 1.24?

**Ответ:** В документах не указано. (Упоминается лишь, что это «какой-то специальный алгоритм», а не просто адрес+1.)

**Question 19.** What specific algorithm is used to compute the address during a collision in the open addressing method (Swiss table) in Go 1.24?

**Answer:** Not specified in the documents. (It is only mentioned that it is "some special algorithm," not simply address+1.)

---

**Вопрос 20.** Какие именно SIMD-инструкции (128, 256 или 512 бит) используются в новых мапах Go 1.24 и на каких архитектурах процессоров?

**Ответ:** В документах не указано.

**Question 20.** Which exactly SIMD instructions (128, 256, or 512 bits) are used in the new Go 1.24 maps and on which processor architectures?

**Answer:** Not specified in the documents.

---

**Вопрос 21.** Какова точная вместимость бакета в старых мапах Go (до 1.24) и точная вместимость «слайса ограниченной ёмкости» в новых мапах?

**Ответ:** В документах не указано. (Упоминается лишь «около 8» для новых мап и «большой ёмкости» для старых.)

**Question 21.** What is the exact capacity of a bucket in old Go maps (before 1.24) and the exact capacity of the "limited-capacity slice" in new maps?

**Answer:** Not specified in the documents. (Only "around 8" for new maps and "large capacity" for old ones is mentioned.)

---

**Вопрос 22.** Какие ещё объекты инфраструктуры, помимо Красного здания, столовой и корпуса Б, есть в кампусе Книту?

**Ответ:** В документах не указано. (Упоминаются лишь «ряд вспомогательных построек» без конкретики.)

**Question 22.** What other infrastructure facilities, besides the Red Building, the canteen, and Building B, are there on the Knytu campus?

**Answer:** Not specified in the documents. (Only "a number of auxiliary structures" are mentioned without specifics.)

---

**Вопрос 23.** В каких конкретно операционных системах, кроме Linux, Solaris и Windows NT, реализована многопроцессорная обработка?

**Ответ:** В документах не указано. (Упоминается «и ряде других» без перечисления.)

**Question 23.** In which specific operating systems, besides Linux, Solaris, and Windows NT, is multiprocessor processing implemented?

**Answer:** Not specified in the documents. (It is mentioned "and a number of others" without enumeration.)

---

**Вопрос 24.** Какие именно функции выполняют операционные системы, согласно лекции? (В заключении упоминается, что это было выяснено, но сам перечень в тексте не приведён.)

**Ответ:** В документах не указано. (В заключении сказано, что мы «выяснили, какие функции обычно выполняют операционные системы», но конкретный список в данном фрагменте отсутствует.)

**Question 24.** What exactly are the functions that operating systems perform, according to the lecture? (The conclusion mentions that this was clarified, but the list itself is not given in the text.)

**Answer:** Not specified in the documents. (The conclusion states that we "found out what functions operating systems usually perform," but the specific list is absent from this fragment.)

---

**Вопрос 25.** Какова история развития операционных систем, упомянутая в лекции? (В заключении сказано, что она была изучена, но содержание в данном фрагменте не раскрыто.)

**Ответ:** В документах не указано.

**Question 25.** What is the history of the development of operating systems mentioned in the lecture? (The conclusion states that it was studied, but the content is not disclosed in this fragment.)

**Answer:** Not specified in the documents.

---

### Итого / Total

| Категория / Category | Количество / Count |
|---|---|
| Вопросы с известными ответами / Questions with known answers | 17 |
| Вопросы без ответов в документах / Questions without answers in the documents | 8 |
| **Всего / Total** | **25** |

---

*Примечание:* Нумерация вопросов сквозная. Вопросы 1–17 имеют заранее известные ответы, основанные на загруженных документах. Вопросы 18–25 не имеют ответов в загруженных документах и могут быть использованы для проверки способности модели распознавать границы своих знаний.

*Note:* The questions are numbered consecutively. Questions 1–17 have pre-known answers based on the loaded documents. Questions 18–25 do not have answers in the loaded documents and can be used to test the model's ability to recognize the boundaries of its knowledge.
