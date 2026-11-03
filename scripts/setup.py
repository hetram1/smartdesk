from scripts.train import main as train
from src.pipeline import SupportPipeline

if __name__ == "__main__":
    train()
    pipeline = SupportPipeline.load()
    print(
        f"Ready: classifier loaded and {len(pipeline.retriever.passages)} policy passages indexed."
    )
