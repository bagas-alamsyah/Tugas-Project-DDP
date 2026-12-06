def get_db_config(cfg) -> dict:
    accepted_acronyms = ['db', 'database']

    for section, v in cfg.items():
        if section in accepted_acronyms:
            return v
        elif isinstance(v, dict):
            result = get_db_config(v)
            if result:
                return result

    return {}