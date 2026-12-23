<p align="center">
  <img src="Paws-Parcels/Assets/Paws-Parcels/Art/AllUi/MainMenu/4K/MainMenu_iconLogoGame.png" alt="Paws & Parcels" width="340">
</p>

<h1 align="center">Маленький фургон. Большие доставки.</h1>

<p align="center">Трёхмерное приключение с доставкой посылок, физикой грузов и историями местных жителей.</p>

<p align="center">
  <img alt="Движок: Unity 6" src="https://img.shields.io/badge/Unity_6-222222?style=flat-square&logo=unity&logoColor=white">
  <img alt="Язык: C#" src="https://img.shields.io/badge/C%23-6841A5?style=flat-square">
  <img alt="Внедрение зависимостей: Zenject" src="https://img.shields.io/badge/Zenject-DB644B?style=flat-square">
  <img alt="Архитектура интерфейса: MVVM" src="https://img.shields.io/badge/MVVM-396B73?style=flat-square">
  <img alt="Статус: MVP" src="https://img.shields.io/badge/MVP-E4B34C?style=flat-square&labelColor=333333">
</p>

<p align="center">
  <a href="README.md">English</a> · <b>Русский</b><br>
  <a href="#об-игре">Об игре</a> · <a href="#мой-вклад">Мой вклад</a> · <a href="#как-устроен-код">Как устроен код</a> · <a href="#запуск-проекта">Запуск проекта</a>
</p>

<p align="center">
  <img src="docs/media/driving.webp" alt="Фургон едет по прибрежному городку" width="800">
</p>

## Об игре

**Paws&Parcels** — игра на Unity, созданная командой **Coffeebreak** для **НТО по профилю «Разработка компьютерных игр»**. Игрок берёт заказы, загружает посылки в фургон, исследует яркий городок и знакомится с его жителями-животными.

Разработка MVP заняла примерно **два месяца**, затем — ещё **неделю доработки на финале**. Команда получила **специальную номинацию Ninsar.Games** и приглашение на стажировку.

### Забрать. Погрузить. Довезти. Доставить.

| Система | Что можно делать в игре |
| --- | --- |
| **Грузы** | Поднимать и бросать предметы, размещать посылки внутри фургона и на крыше, доставлять их по назначению. |
| **Вождение** | Управлять машиной с физикой подвески, рулевого управления и ручного тормоза; следить за топливом и возвращать машину после застревания. |
| **Квесты и диалоги** | Общаться с жителями, проходить задания из нескольких этапов, следовать целям и получать награды. У части заданий есть ограничение по времени. |
| **Навигация** | Искать следующую точку доставки с помощью карты, маркеров и дневника заданий. |
| **Прогресс** | Сохранять и загружать состояние игры; выбирать сохранения с метаданными и скриншотами. |

<p align="center">
  <img src="docs/media/cargo.webp" alt="Подъём посылки и погрузка на крышу фургона" width="720"><br>
  <sub>Погрузка посылки — фрагмент встроенного в игру обучающего видео.</sub>
</p>

## Мой вклад

Я — **[Вячеслав Самуйленко](https://github.com/Ivanaki)**, программист проекта. Отвечал за игровые системы и техническую структуру проекта в Unity:

- Разработал **системы квестов, работы с грузами и сохранений**.
- Организовал приложение через **сервисы** и внедрение зависимостей с **Zenject**.
- Использовал **MVVM** для интерфейса, **R3** и **ObservableCollections** для реактивного состояния.
- Адаптировал **физику машины** под доставку и перевозку грузов.
- Объединил игровые механики, интерфейс и переходы между сценами в MVP.

## Как устроен код

Состояние игры, игровые сервисы и отображение интерфейса разделены. Настройки хранятся в ScriptableObjects; реактивные свойства и сообщения связывают изменения состояния с заданиями и интерфейсом.

| Область | Реализация | С чего начать просмотр |
| --- | --- | --- |
| **Сборка приложения и сцены** | Регистрация зависимостей Zenject, точка входа и параметры переходов между сценами | [GlobalProjectInstaller](Paws-Parcels/Assets/Paws-Parcels/Scripts/Zenject/GlobalProjectInstaller.cs) · [GameEntryPoint](Paws-Parcels/Assets/Paws-Parcels/Scripts/EntryPoints/GameEntryPoint.cs) |
| **Квесты** | Прогресс через сообщения, диалоги, точки назначения, таймеры и награды | [QuestsService](Paws-Parcels/Assets/Paws-Parcels/Scripts/Quests/QuestsService.cs) |
| **Грузы** | Состояние предметов, поднятие и бросок, траектория полёта и погрузка | [ItemsSystem](Paws-Parcels/Assets/Paws-Parcels/Scripts/Items/ItemsSystem.cs) · [PutInCarItemsService](Paws-Parcels/Assets/Paws-Parcels/Scripts/Car%26Player/PutInCarItemsService.cs) |
| **Машина** | Подвеска через raycast, силы колёс, рулевое управление и ручной тормоз | [Car](Paws-Parcels/Assets/Paws-Parcels/Scripts/CarMovement/Logic/Car.cs) · [RaycastSpring](Paws-Parcels/Assets/Paws-Parcels/Scripts/CarMovement/Logic/RaycastSpring.cs) |
| **Сохранения** | JSON-состояние игры, метаданные и скриншоты | [GameStateProvider](Paws-Parcels/Assets/Paws-Parcels/Scripts/Saves/States/GameState/GameStateProvider.cs) |
| **Интерфейс** | ViewModel предоставляет реактивное состояние, Binder связывает его с Unity UI | [OneQuestViewModel](Paws-Parcels/Assets/Paws-Parcels/Scripts/UI/Screens/Quests/OneQuestViewModel.cs) · [OneQuestBinder](Paws-Parcels/Assets/Paws-Parcels/Scripts/UI/Screens/Quests/OneQuestBinder.cs) |

### Технологии

| Категория | Инструменты |
| --- | --- |
| Язык программирования | C# |
| Движок и рендеринг | Unity 6 · Universal Render Pipeline |
| Архитектура | Разделение на сервисы · Zenject · MVVM |
| Реактивное состояние | R3 · ObservableCollections |
| Диалоги и локализация | Yarn Spinner · Unity Localization |
| Ввод и камеры | Unity Input System · Cinemachine |
| Хранение данных | JSON · Newtonsoft.Json |

## Запуск проекта

В репозитории находится **исходный Unity-проект**. Готовая сборка игры пока не опубликована в GitHub Releases.

1. Установить **Unity Hub**, **Git** и **Unity 6000.3.18f1** — версия указана в [ProjectVersion.txt](Paws-Parcels/ProjectSettings/ProjectVersion.txt).
2. Клонировать репозиторий:

   ```bash
   git clone https://github.com/Ivanaki/Paws-Parcels.git
   ```

3. В Unity Hub выбрать **Add project from disk** и указать **внутреннюю папку `Paws-Parcels`**, где лежат `Assets`, `Packages` и `ProjectSettings`.
4. Открыть проект, дождаться импорта ресурсов и загрузки пакетов. Для зависимостей из Git нужен интернет. Если NuGetForUnity сообщит о недостающих пакетах, выполнить его команду **Restore**.
5. Открыть **`Assets/Paws-Parcels/Scenes/Boot.unity`** и нажать **Play**. Из загрузочной сцены игра перейдёт в главное меню, откуда можно начать новую игру.

В настройках указаны сцены Boot, `Assets/MotorHome/Scenes/Core.unity` и `Assets/MotorHome/Scenes/MainMenu.unity`. Их порядок можно проверить в [EditorBuildSettings.asset](Paws-Parcels/ProjectSettings/EditorBuildSettings.asset).

### Сборка WebGL

Для сборки нужен FFmpeg с libx264. Добавьте его в `PATH` или укажите путь к исполняемому файлу в `FFMPEG_PATH` до запуска Unity. Обучающие видео конвертируются в 540p и кешируются в `Library/WebTutorials`. Браузер загружает их при открытии подсказки.

1. В Unity Hub установите **Web Build Support** для Unity 6000.3.18f1. В редакторе откройте **File → Build Profiles → Web** и нажмите **Switch Platform**.
2. Выберите **Build → Paws and Parcels → WebGL**. Готовая игра появится в `Paws-Parcels/Builds/WebGL`. Unity соберёт Addressables автоматически. Если появится предложение включить Debug Build Layout, можно выбрать **No**.
3. Из корня репозитория запустите `node Paws-Parcels/Tools/serve-web.mjs` (Node.js 18+) и откройте [локальную игру](http://127.0.0.1:18473/). Для остановки нажмите Ctrl+C.

[Счётчик FPS, сбор статистики и отчёты по сеансам](docs/WebPerformance.md)

Для замера памяти установите Chrome и пакеты Python `playwright` и `psutil`. При запущенном сервере выполните `python Paws-Parcels/Tools/measure-web-memory.py`. Тест открывает чистый профиль Chrome с окном 960 × 540, запускает игру двойным щелчком и сохраняет снимки в `Paws-Parcels/Logs`. Он показывает пик и медиану за последние три секунды каждого этапа. USS учитывает только собственные резидентные страницы процесса рендеринга, RSS включает и общие страницы. Для проверки общего пика в Windows установите также `pywin32` и добавьте аргументы `--gpu --width 1920`. Тест складывает RAM рендерера и выделенную видеопамять GPU-процесса Chrome в каждом замере. Для бюджета 1 ГБ сравнивайте USS + VRAM с 1000 МБ. Результат с RSS дополнительно включает общие страницы.

Используйте пункт меню проекта для WebGL. Он оставляет в стартовой сборке Boot и MainMenu и временно добавляет Core в локальную группу Addressables. После сборки исходный список сцен восстанавливается. Карту, игровые экраны и плейлист браузер получает при запуске новой игры или загрузке сохранения. Публикуйте каталог Addressables и пакеты из той же сборки, что и плеер.

Для релиза с лимитом 35 МБ запустите из корня репозитория в PowerShell `./Paws-Parcels/Tools/package-web.ps1 -Name WebRelease1`. При каждой публикации задавайте новое имя. Скрипт создаёт копию в `Paws-Parcels/Builds/WebRelease1`, кодирует шесть повторов загрузочной анимации, проверяет размер стартовых файлов и создаёт ZIP. Проверьте объём переданных данных до открытия меню в браузере с пустым кешем.

Для публикации перенесите на сервер всё содержимое папки WebGL, включая `StreamingAssets`. Шаблон поддерживает распаковку Brotli в браузере. Если сервер задаёт `Content-Encoding: br` для `.unityweb`, укажите также `application/wasm` для `.wasm.unityweb` и `application/javascript` для `.js.unityweb`. Отключите повторное сжатие этих файлов. Для MP4 и MP3 разрешите запросы диапазонов байтов. Музыку браузер воспроизводит из `StreamingAssets/Music`. Для новых треков используйте MP3 из `Assets/Paws-Parcels/Audio/Music` с выключенным Preload Audio Data для WebGL. Сохранения остаются в браузере и привязаны к адресу и папке игры.

### Управление с клавиатуры

| Действие | Клавиша |
| --- | --- |
| Движение / управление машиной | **W A S D** |
| Бег пешком | **Left Shift** |
| Прыжок | **Пробел** |
| Взаимодействие / выход из машины | **E** |
| Бросить предмет | **Q** или **G** |
| Ручной тормоз | **Пробел** или **Left Shift** |
| Дневник заданий | **Tab** |
| Карта | **M** |
| Пауза | **Esc** |

Привязки заданы в [InputSystem_Actions.inputactions](Paws-Parcels/Assets/InputSystem_Actions.inputactions). Встроенное обучение объясняет взаимодействие с грузами.

## Команда и авторство

Проект создан командой **Coffeebreak**. Программирование и техническая реализация — **[Вячеслав Самуйленко / Ivanaki](https://github.com/Ivanaki)**. Графика, модели и остальные составляющие игры — результат командной работы; [участники репозитория](https://github.com/Ivanaki/Paws-Parcels/graphs/contributors).

Логотип и записи игрового процесса взяты из самого проекта. Сторонние пакеты и ресурсы сохраняют собственные лицензии и указания авторства.
