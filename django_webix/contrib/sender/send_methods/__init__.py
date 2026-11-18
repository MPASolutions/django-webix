def get_default_user_cost(self, send_method: str, context=None, *args, **kwargs) -> float:
    """
    Get default user cost

    :param self: a user instance
    :param send_method: str of send method
    :param context: optional extra context dict (see `get_extra_context`)
    :param args: Optional arguments
    :param kwargs: optional keyword arguments
    :return: value of cost
    """

    from django_webix.contrib.sender.utils import get_config_from_settings

    method, _ = send_method.split(".", 1)
    method_config = get_config_from_settings(method, user=self, context=context)

    # a send method may have no config at all (e.g. storage): no cost then
    return (method_config or {}).get("cost", 0.0)
