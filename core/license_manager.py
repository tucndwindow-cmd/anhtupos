from license import LicenseStatus, check_license


def get_license_status() -> LicenseStatus:
    return check_license()


def is_activated() -> bool:
    return get_license_status().valid
