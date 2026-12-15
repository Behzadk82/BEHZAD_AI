"""Read-only inventory and environment planning; intentionally no installer."""
from __future__ import annotations
from .catalog import all_components, categories, plan_profile, validate_inventory


def load_inventory():
    return {"entries":all_components(),"categories":categories()}


def summarize(inventory=None):
    inv=inventory or load_inventory(); entries=inv.get("entries",[])
    def count(key):
        out={}
        for item in entries:
            val=item.get(key,"unknown"); out[val]=out.get(val,0)+1
        return dict(sorted(out.items()))
    return {"components":len(entries),"categories":len(inv.get("categories",{})),
            "by_artifact_kind":count("artifact_kind"),"by_install_strategy":count("install_strategy"),
            "by_termux_policy":count("termux_policy"),"installation_claims":0,
            "validation_state":"deferred_until_post_implementation_phase"}


def component_install_plan(component_id, profile):
    from .catalog import get_component
    item=get_component(component_id)
    return {"component_id":item["id"],"name":item["name"],"profile":profile,
            "profile_policy":plan_profile(profile),"component_profile_status":item["runtime_profiles"].get(profile),
            "install_strategy":item["install_strategy"],"activation_requirements":item["activation_requirements"],
            "automatic_install":False}
