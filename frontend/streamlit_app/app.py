try:
    import streamlit as st
except ModuleNotFoundError:
    st = None


def main() -> None:
    if st is None:
        print("Agentic Platform Streamlit UI placeholder")
        return

    st.set_page_config(page_title="Agentic Platform", layout="wide")
    st.title("Agentic Platform")
    st.caption("Document Review Assistant, human review queue, and dashboard shell.")
    st.info("Run the backend health endpoint and seeded Document Review flow to verify Phase 1.")


if __name__ == "__main__":
    main()
