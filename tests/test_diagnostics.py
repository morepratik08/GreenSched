from tests import test_deadlines, test_env_dynamics, test_full_episode, test_reward_dynamics


def test_standalone_diagnostics():
    test_deadlines.main()
    test_env_dynamics.main()
    test_full_episode.main()
    test_reward_dynamics.main()
