"""Use distinct local TCP rendezvous port ranges for independent vLLM engines."""
import os
gpu = os.environ.get("CUDA_VISIBLE_DEVICES", "")
if gpu in {str(i) for i in range(8)}:
    os.environ["VLLM_PORT"] = str(21000 + 256 * int(gpu))
