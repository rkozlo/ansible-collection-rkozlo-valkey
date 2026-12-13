from __future__ import (absolute_import, division, print_function)

__metaclass__ = type

import pytest

from ansible_collections.rkozlo.valkey.plugins.modules.valkey_config import ValkeyConfig


@pytest.fixture
def valkey_config(mocker):
    mock_module = mocker.MagicMock()
    mock_module.check_mode = False
    mock_client = mocker.MagicMock()

    return ValkeyConfig(module=mock_module, client=mock_client, strict=False, normalize_tokens=False, config_rewrite=False)


def test_setup_object(valkey_config):
    assert valkey_config.module is not None
    assert valkey_config.client is not None
    assert valkey_config._config is None
    assert valkey_config._version_config is None


def test_load_configs(valkey_config):
    valkey_config.client.version = {'full': '9.1.2', 'major': 9, 'minor': 1, 'feature': 2}
    valkey_config._load_configs()
    assert valkey_config._version_config is not None
    assert valkey_config._version_config['maxmemory']['immutable'] is False


@pytest.mark.parametrize("settings,expected", [
    ({'mamemory-policy': 'allkeys-lfu'}, {'mamemory-policy': 'allkeys-lfu'}),
    ({'mamemory-policy': 'volatile-ttl'}, {}),
    ({'mamemory-policy': 'allkeys-lfu', 'bind': '0.0.0.1'}, {'mamemory-policy': 'allkeys-lfu', 'bind': '0.0.0.1'}),
    ({'mamemory-policy': 'allkeys-lfu', 'bind': '0.0.0.0'}, {'mamemory-policy': 'allkeys-lfu'}),
    ({'mamemory-policy': 'allkeys-lfu', 'activedefrag': 'yes'}, {'mamemory-policy': 'allkeys-lfu'}),
    ({'mamemory-policy': 'allkeys-lfu', 'activedefrag': 'no'}, {'mamemory-policy': 'allkeys-lfu', 'activedefrag': 'no'}),
])
def test_get_diff_runtime_configs(valkey_config, settings, expected):
    valkey_config._config = {
        'mamemory-policy': 'volatile-ttl',
        'bind': '0.0.0.0',
        'activedefrag': 'yes',
        'save': '',
    }
    result = valkey_config.get_diff_runtime_configs(settings)
    valkey_config.module.fail_json.assert_not_called()
    assert result == expected


@pytest.mark.parametrize("settings,expected", [
    ({'mamemory-policy': 'allkeys-lfu'}, {'mamemory-policy': 'allkeys-lfu'}),
    ({'mamemory-policy': 'volatile-ttl'}, {}),
    ({'mamemory-policy': 'allkeys-lfu', 'bind': '0.0.0.1'}, {'mamemory-policy': 'allkeys-lfu', 'bind': '0.0.0.1'}),
    ({'mamemory-policy': 'allkeys-lfu', 'bind': '0.0.0.0'}, {'mamemory-policy': 'allkeys-lfu'}),
    ({'mamemory-policy': 'allkeys-lfu', 'activedefrag': 'yes'}, {'mamemory-policy': 'allkeys-lfu'}),
    ({'mamemory-policy': 'allkeys-lfu', 'activedefrag': 'no'}, {'mamemory-policy': 'allkeys-lfu', 'activedefrag': 'no'}),
])
def test_get_diff_runtime_configs_with_normalize_tokens(valkey_config, settings, expected):
    valkey_config.normalize_tokens = True
    valkey_config._config = {
        'mamemory-policy': 'volatile-ttl',
        'bind': '0.0.0.0',
        'activedefrag': 'yes',
        'save': '',
    }
    result = valkey_config.get_diff_runtime_configs(settings)
    valkey_config.module.fail_json.assert_not_called()
    assert result == expected


@pytest.mark.parametrize("settings,expected", [
    ({'client-output-buffer-limit': 'normal 0 0 0 slave 268435456 67108864 60 pubsub 33554432 8388608 60'}, {}),
    ({'client-output-buffer-limit': 'normal 0 0 0 slave 256mb 64mb 60 pubsub 33554432 8388608 60'}, {}),
    (
        {'client-output-buffer-limit': 'normal 0 0 0 slave 134217728 33554432 60 pubsub 33554432 8388608 60'},
        {'client-output-buffer-limit': 'normal 0 0 0 slave 134217728 33554432 60 pubsub 33554432 8388608 60'}
    ),
    ({'client-output-buffer-limit': 'normal 0 0 0 replica 268435456 67108864 60 pubsub 33554432 8388608 60'}, {}),
])
def test_get_diff_runtime_configs_with_normalize_tokens_output_buffer(valkey_config, settings, expected):
    valkey_config.normalize_tokens = True
    valkey_config._config = {
        'client-output-buffer-limit': 'normal 0 0 0 slave 268435456 67108864 60 pubsub 33554432 8388608 60',
    }
    result = valkey_config.get_diff_runtime_configs(settings)
    valkey_config.module.fail_json.assert_not_called()
    assert result == expected


@pytest.mark.parametrize("value,expected", [
    ("1000", "1000"),
])
def test_normalize_values(valkey_config, value, expected):
    result = valkey_config.normalize_value(value)
    assert result == expected


def test_load_configs_unsupported_version(valkey_config):
    valkey_config.module.fail_json.side_effect = SystemExit
    valkey_config.client.version = {'full': '99.0.0', 'major': 99, 'minor': 0, 'patch': 0}
    with pytest.raises(SystemExit):
        valkey_config._load_configs()
    assert 'Valkey 99.0 is not supported yet' in valkey_config.module.fail_json.call_args.kwargs['msg']


def test_is_immutable_attr_unknown_config(valkey_config):
    valkey_config.module.fail_json.side_effect = SystemExit
    valkey_config.client.version = {'full': '9.1.2', 'major': 9, 'minor': 1, 'patch': 2}
    with pytest.raises(SystemExit):
        valkey_config.is_immutable_attr('not-existing-config')
    assert 'Config not-existing-config is not known' in valkey_config.module.fail_json.call_args.kwargs['msg']


def test_set_configs_returns_changed_and_immutable(valkey_config):
    valkey_config.client.version = {'full': '9.1.2', 'major': 9, 'minor': 1, 'patch': 2}
    valkey_config._config = {'maxmemory': '0', 'logfile': '', 'appendonly': 'no'}

    changed, changed_configs, immutable = valkey_config.set_configs({'maxmemory': '1kb', 'logfile': 'new_file', 'appendonly': False})

    assert changed is True
    assert changed_configs == [{'name': 'maxmemory', 'before': '0', 'after': '1024'}]
    assert immutable == [{'name': 'logfile', 'before': '', 'after': 'new_file'}]
    valkey_config.client._execute.assert_called_once_with('config_set', 'maxmemory', '1024')


def test_set_configs_only_immutable_skips_config_set(valkey_config):
    valkey_config.client.version = {'full': '9.1.2', 'major': 9, 'minor': 1, 'patch': 2}
    valkey_config._config = {'logfile': ''}

    changed, changed_configs, immutable = valkey_config.set_configs({'logfile': 'new_file'})

    assert changed is False
    assert changed_configs == []
    assert immutable == [{'name': 'logfile', 'before': '', 'after': 'new_file'}]
    valkey_config.client._execute.assert_not_called()


def test_build_diff(valkey_config):
    changed_configs = [
        {'name': 'maxmemory', 'before': '0', 'after': '1024'},
        {'name': 'appendonly', 'before': 'no', 'after': 'yes'},
    ]

    assert valkey_config.build_diff(changed_configs) == {
        'before': {'maxmemory': '0', 'appendonly': 'no'},
        'after': {'maxmemory': '1024', 'appendonly': 'yes'},
    }


def test_build_diff_no_changes(valkey_config):
    assert valkey_config.build_diff([]) == {'before': {}, 'after': {}}


def test_get_diff_runtime_configs_unknown_config(valkey_config):
    valkey_config.module.fail_json.side_effect = SystemExit
    valkey_config._config = {'maxmemory': '0'}

    with pytest.raises(SystemExit):
        valkey_config.get_diff_runtime_configs({'dummy': 'value'})
    assert valkey_config.module.fail_json.call_args.kwargs['msg'] == 'Config dummy is not known by this Valkey server.'
