select
    p.product_id,
    coalesce(t.product_category_name_english, p.product_category_name, 'unknown') as category,
    cast(p.product_weight_g as double)  as weight_g,
    cast(p.product_length_cm as double) * cast(p.product_height_cm as double)
        * cast(p.product_width_cm as double) as volume_cm3
from {{ source('olist', 'products') }} p
left join {{ source('olist', 'category_translation') }} t
    on p.product_category_name = t.product_category_name
