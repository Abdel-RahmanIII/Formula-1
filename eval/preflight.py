"""Demo-day preflight: everything the live demo depends on, checked in about 20 seconds.

    python eval/preflight.py              # all checks
    python eval/preflight.py --no-models  # skip the 4 tiny model calls (no Groq quota used)
    python eval/preflight.py --url http://localhost:8599

Checks (each prints PASS, WARN or FAIL with what to do; secrets are never printed, only whether they are set):
  python version, packages, .env values present, Milestone 1 artifacts, Neo4j Aura reachable and awake,
  each of the 4 models answers a one-word prompt (Groq key valid, quota left, Ollama running with the model pulled),
  Google Fonts reachable (cosmetic: the app falls back to system fonts), the app server answers.
Exit code 1 if any check FAILS (warnings do not fail it).
"""
import argparse
import importlib
import os
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")
results = []


def report(status: str, label: str, advice: str = "") -> None:
    results.append(status)
    print(f"  {status:<4} {label}" + (f"   -> {advice}" if advice and status != "PASS" else ""))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--no-models", action="store_true", help="skip the model calls")
    parser.add_argument("--url", default="http://localhost:8599", help="where the app server runs")
    args = parser.parse_args()

    print("environment")
    version = sys.version_info
    report("PASS" if version[:2] == (3, 11) else "WARN", f"python {version.major}.{version.minor}.{version.micro}",
           "the project targets Python 3.11")
    os.environ.setdefault("USE_TF", "0")                 # as intent/embedding.py does: keep transformers off TensorFlow/Keras 3
    os.environ.setdefault("TRANSFORMERS_NO_TF", "1")
    for package in ("streamlit", "pyvis", "neo4j", "httpx", "sentence_transformers", "lightgbm", "shap", "joblib", "dotenv"):
        try:
            importlib.import_module(package)
            report("PASS", f"package {package}")
        except Exception as error:   # noqa: BLE001
            report("FAIL", f"package {package} ({type(error).__name__})", "pip install -r requirements.txt")
    for name in ("NEO4J_URI", "NEO4J_USERNAME", "NEO4J_PASSWORD", "GROQ_API_KEY"):
        report("PASS" if os.getenv(name) else "FAIL", f"{name} is set in .env", f"add {name} to .env (see .env.example)")
    for name in ("podium_model.joblib", "calibrator.joblib", "model_meta.json", "explainer_config.json", "shap_global_importance.csv"):
        report("PASS" if (ROOT / "artifacts" / name).exists() else "FAIL", f"artifacts/{name}", "restore it from the repository")

    print("\nknowledge graph")
    try:
        from retrieval.graph import run_lookup
        count = run_lookup("graph_status")[0]["results"]
        report("PASS" if count > 20000 else "WARN", f"Neo4j Aura answers: {count:,} results", "the graph looks empty")
    except Exception as error:   # noqa: BLE001
        report("FAIL", f"Neo4j Aura not reachable ({type(error).__name__})",
               "the free instance pauses when idle: resume it in the Aura console, wait 1-2 minutes, rerun")

    print("\nmodels")
    if args.no_models:
        report("WARN", "model calls skipped (--no-models)")
    else:
        from llm.client import LLMError, MODELS, call_llm
        for name, spec in MODELS.items():
            try:
                reply = call_llm([{"role": "user", "content": "Reply with the single word OK."}], name, retries=0)
                report("PASS", f"{name} ({spec['provider']}) answered in {reply['latency_s']:.1f}s")
            except LLMError as error:
                text = str(error)
                advice = ("Ollama is not running: start it with `ollama serve`, then `ollama pull qwen2.5:3b`"
                          if spec["provider"] == "ollama" else
                          "rate limit: wait a minute (free tier: 8,000 tokens per minute)" if "429" in text else
                          "key missing or rejected: check GROQ_API_KEY in .env" if "401" in text or "not set" in text else text[:120])
                report("FAIL", f"{name} ({spec['provider']}) failed", advice)

    print("\nnetwork and server")
    try:
        urllib.request.urlopen("https://fonts.googleapis.com/css2?family=Titillium+Web", timeout=5)
        report("PASS", "Google Fonts reachable")
    except Exception:   # noqa: BLE001
        report("WARN", "Google Fonts not reachable", "cosmetic only: the app falls back to system fonts")
    try:
        health = urllib.request.urlopen(args.url.rstrip("/") + "/_stcore/health", timeout=5).read().decode().strip()
        report("PASS" if health == "ok" else "FAIL", f"app server at {args.url}", "restart it")
    except Exception:   # noqa: BLE001
        report("WARN", f"no app server at {args.url}", "start it: streamlit run app/streamlit_app.py")

    failed, warned = results.count("FAIL"), results.count("WARN")
    print(f"\n{results.count('PASS')} passed, {warned} warnings, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
