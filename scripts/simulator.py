"""Simulator links and starter filename shared by the guide and build scripts."""
SIMULATOR_URL = 'https://github.com/FoxHenderson/DUFS-trading-simulator-2026'
BOILERPLATE_FILENAME = 'dufs-quant-starter.zip'


def guide_context():
    return {
        'simulator_url': SIMULATOR_URL,
        'simulator_repo_name': SIMULATOR_URL.rsplit('/', 1)[-1],
        'simulator_download_url': f'{SIMULATOR_URL}/archive/refs/heads/main.zip',
    }
