try:
    import streamlit as st
except ModuleNotFoundError:
    st = None

from agentic_platform.runtime.config import load_runtime_config


def main() -> None:
    runtime = load_runtime_config()
    if st is None:
        print("Agentic Platform Streamlit UI placeholder")
        print(f"environment={runtime.environment.value}")
        print(f"store_backend={runtime.store_backend.value}")
        print(f"gateway_model_mode={runtime.gateway_model_mode.value}")
        return

    st.set_page_config(page_title="Agentic Platform", layout="wide")
    st.title("Agentic Platform")
    st.caption("Document Review Assistant, human review queue, and dashboard shell.")
    st.info("Run the backend health endpoint and seeded Document Review flow to verify Phase 1.")
    st.code(
        "\n".join(
            [
                f"AGENTIC_ENVIRONMENT={runtime.environment.value}",
                f"PLATFORM_STORE_BACKEND={runtime.store_backend.value}",
                f"GATEWAY_MODEL_MODE={runtime.gateway_model_mode.value}",
                f"POLICY_VERSION={runtime.policy_version}",
            ]
        ),
        language="bash",
    )


if __name__ == "__main__":
    main()
