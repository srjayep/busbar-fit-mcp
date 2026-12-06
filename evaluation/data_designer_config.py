# /// script
# dependencies = ["data-designer==1.1.0"]
# ///
"""Optional samplers for clearance inputs and customer request styles, independent of engineering labels."""

import data_designer.config as dd

STYLES = ("direct", "urgent", "planning", "engineering")


def load_config_builder():
    builder = dd.DataDesignerConfigBuilder()
    builder.add_column(
        dd.SamplerColumnConfig(
            name="request_style",
            sampler_type="category",
            params=dd.CategorySamplerParams(values=list(STYLES)),
        )
    )
    builder.add_column(
        dd.SamplerColumnConfig(
            name="clearance_quarter_mm",
            sampler_type="uniform",
            params=dd.UniformSamplerParams(low=8, high=24, decimal_places=0),
        )
    )
    return builder
