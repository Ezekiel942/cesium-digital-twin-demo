# Digital Twin IDE

A **browser-based, AI-enhanced Cesium.js Digital Twin IDE** with real-time code editing, multi-file project management, sandbox execution, and AI-powered code generation with safety validation.


## Overview

OPENQQUANTIFY Digital Twin IDE is a full-stack web application that enables developers and engineers to:

- **Create and edit digital twin simulations** using CesiumJS with an intuitive, modern IDE interface
- **Write JavaScript code** for 3D scene management, entity creation, sensor simulation, and physics-aware animation
- **Use AI assistance** (powered by OpenAI GPT) to generate, review, and refactor code with context-aware suggestions
- **Execute code safely** in a controlled sandbox environment with pattern matching and dependency validation
- **Manage multi-file projects** (main.js, scene.js, entities.js, sensors.js) with automatic persistence
- **Upload custom 3D models** (GLTF/GLB) and animate them along multi-point paths with camera tracking
- **Monitor execution** with integrated console output, error reporting, and real-time feedback

---

## Features

### 🎯 Core IDE Capabilities

- **Multi-File Editor**: CodeMirror-based JavaScript editor with syntax highlighting, line numbers, and autocomplete
- **Real-Time Preview**: Live CesiumJS viewer with terrain, buildings, and 3D entities
- **File Management**: Organize code across 4 project files with content persistence
- **Sidebar Navigation**: Explorer, Entities Inspector, Sensors Panel, and Functions Documentation
- **Console Output**: In-editor console with color-coded log levels (info, success, warning, error)

### 🤖 AI-Powered Code Generation

- **Context-Aware Queries**: Send your IDE context (all files, current file, scene snapshot) to GPT
- **Unified Diff Patching**: AI returns structured JSON with per-file diffs (not full replacements)
- **Dry-Run Validation**: Server-side validation of AI-generated code before applying patches
- **Safety Guardrails**: Blocks forbidden JavaScript patterns, detects physics risks, enforces clock multiplier limits

### 🛡️ Security & Sandbox

- **Static Pattern Analysis**: Blocks `eval()`, `window.*`, `document.*`, `fetch()`, `import()`, etc.
- **Dependency Checking**: Identifies unqualified and qualified function calls; only permits allowed namespaces
- **Physics Risk Detection**: Prevents infinite loops, ultra-fast intervals/timeouts, and runaway simulations
- **Controlled Global Exposure**: User code only accesses `viewer`, `Cesium`, and sandboxed `console`
- **Function Constructor Isolation**: Wraps code execution in a controlled Function with explicit parameters

### 📐 Cesium Integration

- **Multi-Point Path Animation**: Animate entities along waypoints with smooth SampledPositionProperty interpolation
- **Camera Tracking**: Automatic camera following via `viewer.trackedEntity`
- **Sensor Attachment**: GPS, LIDAR, Camera, and custom sensor definitions
- **3D Model Upload**: Load and replace entity models from local GLTF/GLB files using blob URLs
- **Scene Configuration**: Terrain, OSM buildings, lighting, dynamic scene properties

### 🎨 UI/UX

- **Modern Dark Theme**: Professional color scheme with custom CSS variables
- **Responsive Layout**: Split editor/preview with collapsible sidebar
- **Property Inspector**: Real-time entity property editing
- **Drag & Drop**: Sensor component management
- **Modal Dialogs**: Upload forms with file validation and model positioning
- **Smooth Animations**: Fade-ins, transitions, and visual feedback

---

## Project Structure

```
OpenQQuantify_Company/
├── README.md                          # Project documentation
├── .env                               # Environment variables (API keys, tokens)
├── Server_Host.py                     # Flask server & API implementation
├── ai_response_parser.py              # AI response parsing & validation
├── openai_diagnostic.py               # OpenAI API diagnostics tool
├── templates/
│   └── digital_twin.html              # Single-page IDE app (HTML/CSS/JS)
└── venv/                              # Python virtual environment
```

### Key Files

#### `Server_Host.py` (627 lines)

Flask application serving the IDE frontend and AI API endpoints.

**Responsibilities:**

- Static file serving (HTML, CSS, JavaScript, assets)
- `/api/ai/query` endpoint for AI code generation with IDE context
- Unified diff patching and file validation
- Forbidden pattern scanning and physics risk detection
- Dry-run simulation of patches before returning to frontend
- Health check and optional physics library serving

**Key Functions:**

- `scan_forbidden_patterns()` — Detects unsafe JavaScript patterns
- `scan_physics_risks()` — Identifies physics constraint violations
- `apply_unified_diff()` — Applies structured diffs to code files
- `validate_and_simulate_patchset()` — Dry-runs patches with safety checks
- `build_ai_system_prompt()` — Constructs context-aware prompts for GPT

#### `ai_response_parser.py` (174 lines)

Parsing, validation, and sandboxing utilities for AI-generated code.

**Key Functions:**

- `parse_ai_response_text()` — Extracts per-file code from AI JSON or delimiter format
- `validate_javascript_syntax()` — Uses Node.js to parse JS without executing
- `process_files_from_ai()` — Enforces filename allowlist and returns structured results
- `safe_json_loads()` — Robust JSON parsing with detailed error reporting

**Allowed Filenames:** `main.js`, `scene.js`, `entities.js`, `sensors.js`

#### `openai_diagnostic.py` (50 lines)

Utility for testing OpenAI API connectivity and key configuration.

Run: `python openai_diagnostic.py`

#### `digital_twin.html` (3975 lines)

Single-page application with IDE UI, Cesium viewer, and execution sandbox.

**Key Sections:**

- **Styles** (lines 1-900): Custom CSS theme, layouts, responsive design
- **HTML Structure** (lines 900-1200): Sidebar, editor, preview, modals
- **State Management** (lines 1200-1500): File content, entity tracking, handlers
- **Code Execution Sandbox** (lines 1800-2200): Pattern validation, dependency checking, safe execution
- **UI Initialization** (lines 2200-3000): Event listeners, file management, upload handlers
- **AI Assistant Panel** (lines 3000-3400): Chat interface for querying GPT
- **Scene Setup & Helpers** (lines 3400-3979): Cesium initialization, entity helpers, animations

---

## Installation & Setup

### Prerequisites

- **Python 3.8+**
- **Node.js 14+** (for JavaScript syntax validation)
- **pip** (Python package manager)
- **OpenAI API Key** (get from https://platform.openai.com/api-keys)
- **Cesium Ion Token** (optional, from https://cesium.com/platform/cesium-ion/)

### Step 1: Clone & Navigate

```bash
git clone https://github.com/your-username/OpenQQuantify_Company.git
cd OpenQQuantify_Company
```

### Step 2: Create Virtual Environment

```bash
python -m venv venv
```

Activate virtual environment:

**Windows:**

```bash
venv\Scripts\activate
```

**macOS/Linux:**

```bash
source venv/bin/activate
```

### Step 3: Install Dependencies

```bash
pip install flask python-dotenv openai
```

### Step 4: Configure Environment

Create a `.env` file in the project root:

```env
OPENAI_API_KEY=sk-your-actual-key-here
OPENAI_MODEL=gpt-4o-mini
CESIUM_ION_TOKEN=your-cesium-token-here (optional)
HOST=127.0.0.1
PORT=5000
```

**⚠️ Important:** Never commit `.env` to version control. Add it to `.gitignore`.

### Step 5: Verify Setup

```bash
python openai_diagnostic.py
```

Expected output:

```
=== OpenAI API Diagnostic ===
✔ OPENAI_API_KEY is set
Key prefix: sk-...
Key length: 48

=== /v1/models response ===
HTTP status: 200
```

---

## Running the Server

### Development Mode

```bash
python Server_Host.py
```

Expected output:

```
Starting server on http://127.0.0.1:5000
 * Running on http://127.0.0.1:5000
 * Debug mode: on
```

### Access the IDE

Open your browser and navigate to:

```
http://localhost:5000
```

### Stop the Server

Press `Ctrl+C` in the terminal.

---

## Usage

### 1. Basic Workflow

1. **Open IDE**: Navigate to `http://localhost:5000`
2. **View main.js**: Click on `main.js` in the file explorer
3. **Edit Code**: Modify JavaScript code in the editor
4. **Run Code**: Click the "Run" button or press `Ctrl+Enter`
5. **View Output**: See results in the 3D viewer and console

### 2. Multi-Point Car Animation

Create an animated car that drives along a city path:

```javascript
// Define waypoints
var cityRoadPath = [
  [-74.006, 40.7128, 50], // Times Square
  [-74.005, 40.7138, 50], // Waypoint 2
  [-74.0, 40.7188, 55], // End point
];

// Create car and animate
Cesium.demoCar = Cesium.createCar(null, cityRoadPath[0]);
Cesium.loadCityPath(Cesium.demoCar, cityRoadPath, 30); // 30 sec duration
Cesium.trackEntity(Cesium.demoCar); // Camera follows
```

### 3. Upload Custom 3D Model

1. Click **"Upload Car Model"** button in toolbar
2. Select a `.gltf` or `.glb` file from your computer
3. Model replaces the default car
4. Animation continues with new model

### 4. Attach Sensors

```javascript
Cesium.attachSensor(Cesium.demoCar, 'GPS');
Cesium.attachSensor(Cesium.demoCar, 'LIDAR');
Cesium.attachSensor(Cesium.demoCar, 'Camera');
```

### 5. Use AI Assistant

1. Click **"AI Assistant"** button
2. Enter a prompt (e.g., "Add a red marker at longitude 5.99, latitude 5.49")
3. AI generates code patches with full context
4. Review and apply patches to your files

### 6. Inspect & Modify Entities

1. Click on an entity in the scene
2. Properties panel shows position, rotation, color, model URI
3. Edit values directly and click "Update"

---

## Architecture

### High-Level Flow


### Execution Sandbox (In Browser)

1. **Code Input**: User writes or AI generates JavaScript
2. **Static Analysis**: Patterns matched against `FORBIDDEN_JS_PATTERNS`
3. **Dependency Check**: Unqualified/qualified identifiers validated
4. **Safe Execution**: Code wrapped in `Function(viewer, Cesium, console, ...)`
5. **Output**: Results rendered in Cesium viewer and console

### AI Integration

1. **User Query** + **IDE Context** → API call
2. **Server validates** context & builds system prompt
3. **GPT generates** patches with per-file diffs
4. **Server validates** patches (pattern scan, physics check, dry-run)
5. **Client applies** patches to editor (on user approval)

---

## API Reference

### GET `/`

Serves the IDE HTML.

**Response:** HTML single-page app

---

### POST `/api/ai/query`

Generate AI code patches with full IDE context.

**Request Body:**

```json
{
  "user_prompt": "Add a red marker at [lon, lat] and animate it",
  "ide": {
    "current_file": "main.js",
    "files": {
      "main.js": "...",
      "scene.js": "...",
      "entities.js": "...",
      "sensors.js": "..."
    },
    "scene": {
      "camera_position": {...},
      "entities": [...]
    }
  }
}
```

**Response (Success):**

```json
{
  "success": true,
  "message": "Generated 2 patches for main.js and entities.js",
  "patches": [
    {
      "file": "main.js",
      "op": "patch",
      "diff": "--- a/main.js\n+++ b/main.js\n@@ -10,3 +10,7 @@..."
    }
  ],
  "suggested_actions": {
    "run_after_apply": true
  },
  "safety": {
    "warnings": [],
    "blocked": false
  }
}
```

**Response (Blocked):**

```json
{
  "success": true,
  "message": "Changes blocked by safety validation.",
  "patches": [],
  "suggested_actions": {"run_after_apply": false},
  "safety": {
    "warnings": ["eval() detected", "clock.multiplier too high: 5000"],
    "blocked": true,
    "errors": [...]
  }
}
```

---

### GET `/health`

Health check endpoint.

**Response:**

```json
{
  "status": "ok",
  "ai": true,
  "model": "gpt-4o-mini"
}
```

---

## Security & Sandbox

### Forbidden JavaScript Patterns

The sandbox **blocks** these patterns in user/AI code:

- `eval(...)`
- `new Function(...)`
- `window.*`
- `document.*`
- `localStorage`, `sessionStorage`
- `XMLHttpRequest`
- `fetch(...)`
- `WebSocket`
- `import(...)`, `require(...)`
- `.innerHTML`

### Physics Risk Detection

The server detects and warns about:

- Infinite loops: `while(true)` or `for(;;)`
- Ultra-fast intervals: `setInterval(fn, 0-9)`
- Ultra-fast timeouts: `setTimeout(fn, 0-9)`
- High clock multipliers: `viewer.clock.multiplier > 200`

### Dependency Validation

Only these globals are exposed to user code:

- `viewer` — CesiumJS Viewer instance (proxied)
- `Cesium` — Cesium namespace with safe APIs
- `console` — Sandboxed console (log, error, warn)
- Known helpers: `addPoint`, `createSensor`, `createEntity`, etc.

### Execution Model

```javascript
// User code is NOT directly executed
// Instead, it's wrapped in a controlled Function:

const func = new Function(
  'viewer',
  'Cesium',
  'console', // allowed globals
  userCode // user's code
);

func(safeViewer, Cesium, sandboxConsole); // execute with safe objects
```

---

## Development

### Adding a New Helper Function

1. Define the function in `digital_twin.html` (lines 1400-1700, exposed on `Cesium.*`)
2. Add its name to `KNOWN_HELPERS` array in the dependency checker
3. Test in sandbox: user code can now call it without "missing dependency" error

**Example:**

```javascript
// In digital_twin.html
Cesium.myHelper = function(arg) {
  // Implementation
};

// In JavaScript dependency checker (digital_twin.html, line ~1930)
const KNOWN_HELPERS = [..., 'myHelper'];  // Add here
```

### Extending Sandbox Rules

Edit `Server_Host.py`:

```python
# Add forbidden patterns
FORBIDDEN_JS_PATTERNS = [
    ...,
    r"\bforbiddenApi\s*\(",
]

# Add physics risks
PHYSICS_RISKY_PATTERNS = [
    ...,
    r"myRiskyPattern",
]
```

### Debugging AI Response

1. Check `/health` endpoint to verify OpenAI connectivity
2. Run `python openai_diagnostic.py`
3. Review `Server_Host.py` logs for patch validation errors
4. Check browser console for JavaScript execution errors

---

## Deployment

### Heroku

1. **Create Procfile:**

   ```
   web: python Server_Host.py
   ```

2. **Set environment variables:**

   ```bash
   heroku config:set OPENAI_API_KEY=sk-...
   heroku config:set CESIUM_ION_TOKEN=eyJ...
   heroku config:set HOST=0.0.0.0
   ```

3. **Deploy:**
   ```bash
   git push heroku main
   ```

### Docker

```dockerfile
FROM python:3.9-slim
WORKDIR /app
COPY . .
RUN pip install -r requirements.txt
EXPOSE 5000
CMD ["python", "Server_Host.py"]
```

Build & run:

```bash
docker build -t digital-twin-ide .
docker run -p 5000:5000 \
  -e OPENAI_API_KEY=sk-... \
  -e CESIUM_ION_TOKEN=eyJ... \
  digital-twin-ide
```

---

## Troubleshooting

### "OPENAI_API_KEY is not set"

**Solution:** Add to `.env`:

```env
OPENAI_API_KEY=sk-your-key-here
```

### "Blocked execution: missing dependencies: URL.createObjectURL"

**Solution:** File validation/upload happens in **browser context** (not sandbox). Pass only the blob URL to the sandboxed function.

### "Invalid hunk header in diff"

**Solution:** AI-generated diffs may have formatting issues. Check GPT response in browser console. Server will reject invalid diffs before applying.

### Car model doesn't animate

**Solution:** Ensure `Cesium.loadCityPath()` and `Cesium.trackEntity()` are called. Check timeline is playing (`Play` button).

---

## Contributing

1. **Fork** the repository
2. **Create a feature branch**: `git checkout -b feature/my-feature`
3. **Make changes** and test thoroughly
4. **Commit with clear messages** (see [Git Commit Guide](#git-commit-guide) below)
5. **Push** and open a **Pull Request**

---

## Git Commit Guide

When pushing to GitHub, use **clear, atomic commits** with meaningful messages. See the [Commit Strategy](#commit-strategy) section below.

---

## License

This project is licensed under the **MIT License** — see `LICENSE` file for details.

---

## Contact & Support

For issues, questions, or suggestions:

- **GitHub Issues**: [OpenQQuantify_Company/issues](https://github.com/your-username/OpenQQuantify_Company/issues)
- **Email**: your-email@example.com

---

**Last Updated:** February 1, 2026
