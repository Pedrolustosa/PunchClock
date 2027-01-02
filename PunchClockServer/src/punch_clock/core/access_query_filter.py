import logging

PATH_ARGUMENT = 2


class AccessQueryFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        arguments = record.args
        if isinstance(arguments, tuple) and len(arguments) > PATH_ARGUMENT:
            path = arguments[PATH_ARGUMENT]
            if isinstance(path, str) and "?" in path:
                values = list(arguments)
                values[PATH_ARGUMENT] = path.split("?", 1)[0]
                record.args = tuple(values)
        return True
