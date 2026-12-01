"""Entry point for the archived spectral-error diagnostic."""

CHECKPOINTS = (20,)
MODELS = ("pima", "pca")

if __name__ == "__main__":
    from historical_worker import main
    main()
