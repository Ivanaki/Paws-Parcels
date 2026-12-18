<p align="center">
  <img src="Paws-Parcels/Assets/Paws-Parcels/Art/AllUi/MainMenu/4K/MainMenu_iconLogoGame.png" alt="Paws & Parcels" width="340">
</p>

<h1 align="center">A little van. A lot to deliver.</h1>

<p align="center">A 3D delivery adventure about driving, loading cargo and helping the locals.</p>

<p align="center">
  <img alt="Engine: Unity 6" src="https://img.shields.io/badge/Unity_6-222222?style=flat-square&logo=unity&logoColor=white">
  <img alt="Language: C#" src="https://img.shields.io/badge/C%23-6841A5?style=flat-square">
  <img alt="Dependency injection: Zenject" src="https://img.shields.io/badge/Zenject-DB644B?style=flat-square">
  <img alt="UI architecture: MVVM" src="https://img.shields.io/badge/MVVM-396B73?style=flat-square">
  <img alt="Status: MVP" src="https://img.shields.io/badge/MVP-E4B34C?style=flat-square&labelColor=333333">
</p>

<p align="center">
  <b>English</b> · <a href="README.ru.md">Русский</a><br>
  <a href="#the-game">The game</a> · <a href="#my-contribution">My contribution</a> · <a href="#inside-the-code">Inside the code</a> · <a href="#run-the-project">Run the project</a>
</p>

<p align="center">
  <img src="docs/media/driving.webp" alt="The delivery van driving around the coastal town" width="800">
</p>

## The game

**Paws&Parcels** is a Unity game made by **Coffeebreak** for the **National Technology Olympiad (NTO), Game Development track**. Take delivery jobs, load parcels into your van, explore a colourful town and meet its animal residents.

The MVP was completed in approximately **two months**, followed by **one week of work during the finals**. The team received a **special nomination from Ninsar.Games** and an invitation to an internship.

### Pick up. Pack. Drive. Deliver.

| System | What happens in the game |
| --- | --- |
| **Cargo** | Pick up and throw items, place parcels inside the van or on its roof, and deliver them to their destinations. |
| **Driving** | Drive with physics-based suspension, steering and handbrake behaviour; manage fuel and recover the van when needed. |
| **Quests & dialogue** | Talk to residents, progress through multi-stage missions, follow objectives and earn rewards. Some missions have time limits. |
| **Navigation** | Use the map, destination markers and quest diary to find your next stop. |
| **Progress** | Save and load game state, with save-slot metadata and screenshot previews. |

<p align="center">
  <img src="docs/media/cargo.webp" alt="Picking up a parcel and loading it onto the van's roof" width="720"><br>
  <sub>Cargo loading — footage from the project's in-game tutorial.</sub>
</p>

## My contribution

I'm **[Vyacheslav Samuilenko](https://github.com/Ivanaki)**, the project's programmer. My work covered the gameplay systems and the technical structure of the Unity project:

- Built the **quest, cargo and save systems**.
- Organised the application into **services**, connected through **Zenject** dependency injection.
- Used **MVVM** for the interface, with reactive state through **R3** and **ObservableCollections**.
- Adapted the **vehicle physics** for the delivery gameplay and transporting cargo.
- Integrated gameplay, UI and scene transitions into the MVP.

## Inside the code

The project separates game state, gameplay services and UI presentation. ScriptableObjects hold game configuration; reactive properties and messages connect state changes to quests and interface updates.

| Area | Implementation | Start reading |
| --- | --- | --- |
| **Composition & scene flow** | Zenject bindings, application entry point and scene transition parameters | [GlobalProjectInstaller](Paws-Parcels/Assets/Paws-Parcels/Scripts/Zenject/GlobalProjectInstaller.cs) · [GameEntryPoint](Paws-Parcels/Assets/Paws-Parcels/Scripts/EntryPoints/GameEntryPoint.cs) |
| **Quests** | Message-driven mission progress, dialogue objectives, destinations, timers and rewards | [QuestsService](Paws-Parcels/Assets/Paws-Parcels/Scripts/Quests/QuestsService.cs) |
| **Cargo** | Item state, pickup/drop logic, throwing trajectories and loading interactions | [ItemsSystem](Paws-Parcels/Assets/Paws-Parcels/Scripts/Items/ItemsSystem.cs) · [PutInCarItemsService](Paws-Parcels/Assets/Paws-Parcels/Scripts/Car%26Player/PutInCarItemsService.cs) |
| **Vehicle** | Raycast suspension, wheel forces, steering and handbrake logic | [Car](Paws-Parcels/Assets/Paws-Parcels/Scripts/CarMovement/Logic/Car.cs) · [RaycastSpring](Paws-Parcels/Assets/Paws-Parcels/Scripts/CarMovement/Logic/RaycastSpring.cs) |
| **Persistence** | JSON game state, save metadata and screenshot previews | [GameStateProvider](Paws-Parcels/Assets/Paws-Parcels/Scripts/Saves/States/GameState/GameStateProvider.cs) |
| **UI** | ViewModels expose reactive state; binders connect it to Unity UI | [OneQuestViewModel](Paws-Parcels/Assets/Paws-Parcels/Scripts/UI/Screens/Quests/OneQuestViewModel.cs) · [OneQuestBinder](Paws-Parcels/Assets/Paws-Parcels/Scripts/UI/Screens/Quests/OneQuestBinder.cs) |

### Stack

| Category | Tools |
| --- | --- |
| Language | C# |
| Engine & rendering | Unity 6 · Universal Render Pipeline |
| Architecture | Service separation · Zenject · MVVM |
| Reactive state | R3 · ObservableCollections |
| Dialogue & localisation | Yarn Spinner · Unity Localization |
| Input & cameras | Unity Input System · Cinemachine |
| Persistence | JSON · Newtonsoft.Json |

## Run the project

This repository contains the **Unity source project**. A downloadable game build is not currently published in GitHub Releases.

1. Install **Unity Hub**, **Git** and **Unity 6000.3.18f1** — the version recorded in [ProjectVersion.txt](Paws-Parcels/ProjectSettings/ProjectVersion.txt).
2. Clone the repository:

   ```bash
   git clone https://github.com/Ivanaki/Paws-Parcels.git
   ```

3. In Unity Hub, select **Add project from disk** and choose the **inner `Paws-Parcels` folder**, which contains `Assets`, `Packages` and `ProjectSettings`.
4. Open the project and let Unity finish importing assets and resolving packages. An internet connection is needed for Git-based dependencies. If NuGetForUnity reports missing packages, use its **Restore** command.
5. Open **`Assets/Paws-Parcels/Scenes/Boot.unity`** and press **Play**. Boot leads to the main menu; start a new game from there.

The configured scenes are Boot, `Assets/MotorHome/Scenes/Core.unity` and `Assets/MotorHome/Scenes/MainMenu.unity`. See [EditorBuildSettings.asset](Paws-Parcels/ProjectSettings/EditorBuildSettings.asset) for their order.

### WebGL build

The build requires FFmpeg with libx264. Add it to `PATH` or set `FFMPEG_PATH` to the executable before starting Unity. Tutorial clips are encoded at 540p, cached in `Library/WebTutorials` and fetched when the tutorial opens.

1. Install **Web Build Support** for Unity 6000.3.18f1 in Unity Hub. In the Editor, open **File → Build Profiles → Web** and choose **Switch Platform**.
2. Select **Build → Paws and Parcels → WebGL**. Unity builds Addressables automatically and writes the game to `Paws-Parcels/Builds/WebGL`. Choose **No** if prompted about the optional Debug Build Layout report.
3. From the repository root, run `node Paws-Parcels/Tools/serve-web.mjs` (Node.js 18+) and open the [local game](http://127.0.0.1:18473/). Press Ctrl+C to stop the server.

To measure memory, install Chrome and the Python packages `playwright` and `psutil`. With the server running, run `python Paws-Parcels/Tools/measure-web-memory.py`. The test uses a fresh Chrome profile at 960 × 540, double-clicks to start the game and saves screenshots to `Paws-Parcels/Logs`. It reports each stage’s peak and the median of its final three seconds. USS counts private resident pages of the renderer process. RSS also includes shared pages. For a combined peak on Windows, install `pywin32` and add `--gpu --width 1920`. Each sample combines renderer RAM with dedicated VRAM of the Chrome GPU process. Compare USS + VRAM against 1000 MB for the 1 GB budget. The RSS result also includes shared pages.

Use the project WebGL menu command. It builds Boot and MainMenu into the player and temporarily adds Core to the local Addressables group. The original scene list is restored after the build. Starting a new game or loading a save fetches the map, gameplay screens and playlist. Deploy the catalog and bundles from the same build as the player.

To package a release with a 35 MB startup budget, run `./Paws-Parcels/Tools/package-web.ps1 -Name WebRelease1` in PowerShell from the repository root. Choose a new name each time. This creates a copy under `Paws-Parcels/Builds/WebRelease1`, encodes six cycles of the loading animation, checks startup file sizes and writes a ZIP. Verify the actual transfer through the main menu in a fresh browser session.

Deploy the entire WebGL folder including `StreamingAssets`. The template supports browser-side Brotli fallback. If serving `.unityweb` with `Content-Encoding: br`, set `application/wasm` for `.wasm.unityweb` and `application/javascript` for `.js.unityweb`. Avoid double compression. Enable byte ranges for MP4 and MP3 files. The browser streams music from `StreamingAssets/Music`. Add playlist tracks as MP3 files under `Assets/Paws-Parcels/Audio/Music` with Preload Audio Data disabled for WebGL. Saves are local to the browser, origin and game directory.

### Keyboard controls

| Action | Key |
| --- | --- |
| Move / drive | **W A S D** |
| Sprint on foot | **Left Shift** |
| Jump | **Space** |
| Interact / exit the van | **E** |
| Drop an item | **Q** or **G** |
| Handbrake | **Space** or **Left Shift** |
| Quest diary | **Tab** |
| Map | **M** |
| Pause | **Esc** |

Bindings are defined in [InputSystem_Actions.inputactions](Paws-Parcels/Assets/InputSystem_Actions.inputactions). The in-game tutorial explains cargo interactions.

## Team & credits

Created by **Coffeebreak**. Programming and technical implementation: **[Vyacheslav Samuilenko / Ivanaki](https://github.com/Ivanaki)**. Art, models and other production work were a team effort; see the [repository contributors](https://github.com/Ivanaki/Paws-Parcels/graphs/contributors).

The logo and gameplay footage shown here come from the project. Third-party packages and assets retain their respective licences and attribution.
