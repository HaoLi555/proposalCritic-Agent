"""Compatibility entry point: streamlit run app.py."""
import runpy

runpy.run_module('proposal_critic.web_app', run_name='__main__')
