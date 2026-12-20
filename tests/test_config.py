from chargegap.utils.config import load_config, load_weights


def test_load_config_returns_settings():
    cfg = load_config()
    assert cfg["seed"] == 42
    assert cfg["splits"]["validation_cutoff"] < min(cfg["splits"]["retro_cutoffs"])
    assert cfg["splits"]["train_end"] < min(cfg["splits"]["test_years"])


def test_weights_sum_to_one():
    g = load_weights()["gap"]
    assert abs(g["w_ac"] + g["w_dc"] - 1) < 1e-9
    assert abs(g["w_relative"] + g["w_absolute"] - 1) < 1e-9
