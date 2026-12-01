"""Frozen tasks and acquisition budget for the measured-library replay."""

CAMPAIGN = "p4-experimental-structure-replay-v1"
START_COUNT = 24
INITIAL = 10
HORIZON = 60
MODEL_SEED = 100
ARMS = ("composition", "pca", "matern_mean")
DATASETS = {
    "feco_kerr": ("FeCoNi_kerr_921.npz",
                 "52439a7428685fa876ba60a2564958761b601d99b56df952c4995ef35fbac73d",
                 "y", 921, 89, 411857663, "mrad"),
    "feco_coercivity": ("FeCoNi_coercivity_921.npz",
                        "868eb94a5e7a55be736e30076217c8b0d06a455068a95c2233860d9a8131cf16",
                        "y", 921, 89, 411857663, "mT"),
    "fegapd_squid": ("FeGaPd_CAMEO_modified_278.npz",
                    "0bc9206cb677c22578099c18fc7f56fdbdc31dbbc04a020935750c89f58218a6",
                    "y_raw_scanning_SQUID", 278, 551, 852474617, "archived voltage"),
    "nbvmno_gap": ("Nb_V_Mn_O_bandgap_exact300.npz",
                   "ee15f4ae8ca27ed8ce104c7d21b3256fc839c4a2343b6618969d40d266f1ff62",
                   "y", 300, 2082, 761000187, "eV"),
}
