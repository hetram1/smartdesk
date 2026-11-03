from src.pipeline import SupportPipeline

if __name__ == "__main__":
    pipeline = SupportPipeline.load(rebuild=True)
    print(
        f"Indexed {len(pipeline.retriever.passages)} passages; "
        f"dimension {pipeline.retriever.index.d}; fingerprint {pipeline.retriever.fingerprint}"
    )
