# Staging

Modelos de la capa staging de dbt.
Parten de los datos raw cargados en MotherDuck.

`_airbyte_extracted_at` es un timestamp sin zona horaria y está en UTC (confirmado con una query).
Por eso se puede ignorar el warning `dbt9002` de `dbt freshness`, que avisa que asume UTC.
