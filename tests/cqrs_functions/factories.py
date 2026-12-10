from cdk_auto_platform.packages.cqrs_functions.declarations import FeatureDeclaration, FunctionDeclaration


def _declaration(wanted):
    return FunctionDeclaration() if wanted else None


def feature(domain, name, command=True, query=True):
    return FeatureDeclaration(
        domain=domain, feature=name, command=_declaration(command), query=_declaration(query)
    )
