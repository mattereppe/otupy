:orphan:

Run Context Discovery with an existing XBOM
===========================================

This demo runs Context Discovery on your computer using a single XBOM
file actuator. The actuator serves a snapshot of a 5G testbed, so you can
explore the services and their relationships without deploying the testbed
or connecting to its original actuators.

The `full-testbed.json dataset <https://github.com/mattereppe/otupy/blob/main/datasets/ctxd/full-testbed.json>`_
combines data collected from multiple actuators. It describes an Open5GS
network deployed on Kubernetes, with the Kubernetes cluster running on
OpenStack. The dataset uses otupy's ``ctxd`` format, so the service and link
records can be reused directly in the file actuator configuration.

Before you start
----------------

Use a checkout of the `otupy repository <https://github.com/mattereppe/otupy>`_
with otupy and its dependencies installed in a Python environment.
You also need `jq <https://jqlang.org/>`_ and
`Mike Farah's yq <https://github.com/mikefarah/yq>`_ (version 4).

Start in the root of the checkout. The commands below copy the dataset
and templates into a separate demo directory. If you download the dataset
from GitHub separately, use **Download raw file** and save it as
``full-testbed.json`` in that directory.

.. code-block:: bash

   mkdir -p discovery-demo/actuators
   cp datasets/ctxd/full-testbed.json discovery-demo/
   cp src/otupy/apps/connector/config-templates/xbom-file.yaml.template discovery-demo/
   cp src/otupy/apps/connector/config-templates/connector.yaml discovery-demo/connector-demo.yaml
   cp src/otupy/apps/ctxd/discovery.yaml.template discovery-demo/discovery-demo.yaml
   cd discovery-demo

Configure the XBOM file actuator
--------------------------------

Each entry in the dataset's ``services`` array wraps a ``service`` object.
Likewise, each entry in ``links`` wraps a ``link`` object. Extract the inner
objects and convert the two resulting lists to YAML.

.. code-block:: bash

   jq '[.services[] | .service]' full-testbed.json | yq -o=yaml -P > services.yaml
   jq '[.links[] | .link]' full-testbed.json | yq -o=yaml -P > links.yaml

In the `XBOM file actuator template <https://github.com/mattereppe/otupy/blob/main/src/otupy/apps/connector/config-templates/xbom-file.yaml.template>`_,
replace the sample ``services`` and ``links`` lists with the extracted lists
and set ``specifiers.asset_id`` to ``xbom-demo``. The following command makes
all three changes and writes the completed configuration to
``actuators/xbom-file.yaml``.

.. code-block:: bash

   yq -p=yaml -o=yaml '
     ."xbom-file-example".specifiers.asset_id = "xbom-demo" |
     ."xbom-file-example".services = load("services.yaml") |
     ."xbom-file-example".links = load("links.yaml")
   ' xbom-file.yaml.template > actuators/xbom-file.yaml

Keep only the completed actuator configuration in ``actuators/``. The
Connector loads the configuration files in that directory. The extracted
lists are intermediate files and can stay in ``discovery-demo/``.

Configure the Connector
-----------------------

In ``connector-demo.yaml``, change the top-level ``configs`` setting to
point to the directory containing the actuator configuration.

.. code-block:: yaml

   configs: "actuators"

Keep the other settings from the `Connector template <https://github.com/mattereppe/otupy/blob/main/src/otupy/apps/connector/config-templates/connector.yaml>`_.
By default, the Connector listens on ``127.0.0.1:8080`` and accepts OpenC2
commands at ``/.well-known/openc2``.

Configure Discovery
-------------------

Open ``discovery-demo.yaml``, the copy of the `Discovery template <https://github.com/mattereppe/otupy/blob/main/src/otupy/apps/ctxd/discovery.yaml.template>`_.
Replace the existing ``publishers`` and ``services`` sections in full.
Set the existing ``recursive`` option to ``false`` so Discovery queries only
the local actuator, even if the snapshot contains references to remote peers.

.. code-block:: yaml

   recursive: false

   publishers:
     file:
       name: demo-imati.txt
       path: .

   services:
     - host: 127.0.0.1
       port: 8080
       endpoint: /.well-known/openc2
       encoding: json
       transfer: http
       actuator:
         asset_id: xbom-demo
       profile: x-xbom

The ``services`` list here identifies the OpenC2 endpoints to query. The
list in ``actuators/xbom-file.yaml`` describes the services returned by the
actuator. A single endpoint can therefore provide the entire testbed snapshot.

If you chose a different port or identifier, match ``port`` to the Connector's
``consumer.port`` and ``actuator.asset_id`` to the file actuator's
``specifiers.asset_id``. Keep ``loop: 1`` for a single discovery round.

Run the demo
------------

Open two terminals in the otupy repository root. Activate the Python
environment in **both terminals**. If your environment is in ``.venv``,
run ``source .venv/bin/activate`` in each terminal before continuing.

**Terminal 1** — Start the Connector first and leave it running.

.. code-block:: bash

   cd discovery-demo
   python3 ../src/otupy/apps/connector/connector.py -c connector-demo.yaml

**Terminal 2** — Once the Connector is listening, start Discovery.

.. code-block:: bash

   cd discovery-demo
   python3 ../src/otupy/apps/ctxd/discovery.py -c discovery-demo.yaml

Both commands run from the demo directory so the relative paths in the
configuration files resolve there. If you renamed either configuration
file, pass its new name after ``-c``.

After one round, open ``discovery-demo/demo-imati.txt`` from the repository
root to inspect the collected services and links. The file publisher
appends new results on subsequent runs. Press **Ctrl+C** in the first
terminal to stop the Connector when you finish.
