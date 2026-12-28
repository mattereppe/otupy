:orphan:

Deploy Context Discovery on Kubernetes
======================================

The ``discovery`` application acts as an OpenC2 Producer. It queries a
MIRANDA Connector for information about the resources managed by an XBOM
actuator. This example runs one discovery round and writes the result
to a file.

.. note::

   Deploy Discovery in a separate, client-side Kubernetes cluster. This
   setup is intended for a client that queries XBOM Connectors running
   in other clusters. Run the deployment command against the client
   cluster only. Discovery communicates with the remote Connector over
   OpenC2 and needs no credentials for the remote Kubernetes API.

Prepare the manifest
--------------------

Copy the `Discovery manifest template <https://github.com/mattereppe/otupy/blob/main/manifests/k8s/discovery.yaml.tmpl>`_
from ``manifests/k8s/`` in the otupy repository and save it as
``discovery.yaml``. The template defines a ConfigMap, a NodePort Service
and a StatefulSet with one replica.

Make the following changes to the deployment template and the example
request below.

* **ConfigMap** — Replace the ``data`` section of ``discovery-config`` with
  the configuration shown in the next section.
* **Discovery API** — The Service maps NodePort ``30980`` to port ``80`` in
  the Discovery Pod. If you change ``nodePort`` in the template, use the
  same port in the ``/start`` URL. Replace ``discovery.example.org`` in that
  URL with a client cluster node address reachable from your machine.
* **XBOM Connector** — In ``start.json``, replace ``connector.example.org``
  with a remote Connector address reachable from the Discovery Pod.
  Set ``port`` to the port exposed by that Connector, here ``30980``.

The client cluster must have the chosen NodePort available and be able
to pull ``ghcr.io/mattereppe/discovery:latest``. Restrict access to the
Discovery API to trusted clients.

.. warning::

   This example uses plain HTTP for debugging and testing only. In
   production, use HTTPS for both the Discovery API and the connection
   from Discovery to the XBOM Connector.

Configure Discovery
-------------------

In the ``discovery-config`` ConfigMap, replace the entire ``data`` section
with the block below. The indented text under ``discovery.yaml: |`` is the
application configuration mounted at ``/config/discovery.yaml`` inside
the container. Leave the Service and StatefulSet unchanged.

.. code-block:: yaml

   data:
     discovery.yaml: |
       name: "demo-discovery"
       frequency: 10
       loop: 1
       xbom_format: "ctxd"
       xbom_encoding: "json"
       recursive: false
       publishers:
         file:
           path: "/tmp"
           name: "discovery.json"
       logger:
         version: 1
         formatters:
           otupy:
             (): otupy.LogFormatter
             datetime: true
             name: true
         handlers:
           console:
             class: logging.StreamHandler
             formatter: otupy
             level: INFO
         loggers:
           otupy.apps.ctxd:
             handlers: [console]
             level: INFO

This configuration uses the file publisher only. Remove the template's
Kafka settings along with the rest of the original ``data`` section.
The publisher appends results to ``/tmp/discovery.json`` inside the
container. The template provides no persistent storage for this file.
Use a persistent volume or an external publisher to retain results
across Pod replacements.

Deploy the application
----------------------

With ``kubectl`` configured for the client cluster, apply the edited manifest
in an existing namespace. This example uses ``default``.

.. code-block:: bash

   kubectl -n default apply -f discovery.yaml

The template starts ``discovery.py`` with ``--api``. This starts the HTTP
service and loads the configuration defaults. To launch a discovery
round, submit the target service to the running API.

Start a discovery round
-----------------------

Save the following request as ``start.json``. Set ``host`` and ``port`` to
the remote Connector endpoint. Replace ``xbom-kubernetes-demo`` with the
exact ``specifiers.asset_id`` configured for the remote XBOM actuator.

.. code-block:: json

   {
     "name": "demo-discovery",
     "loop": 1,
     "frequency": 10,
     "publishers": {
       "file": {"path": "/tmp", "name": "discovery.json"}
     },
     "services": [
       {
         "host": "connector.example.org",
         "port": 30980,
         "endpoint": "/.well-known/openc2",
         "encoding": "json",
         "transfer": "http",
         "actuator": {"asset_id": "xbom-kubernetes-demo"}
       }
     ]
   }

Once the Discovery API is available, send the request to the client
cluster's Discovery node address.

.. code-block:: bash

   curl -X POST 'http://discovery.example.org:30980/start' \
     -H 'Content-Type: application/json' \
     --data-binary @start.json

The API returns a task identifier. Discovery queries only the listed
Connector because ``recursive`` is false. With ``loop: 1``, the task ends
after one round and the API remains available for further requests.
For continuous discovery, set ``loop`` to ``-1`` in ``start.json``.
The ``frequency`` value then sets the delay in seconds between rounds.

The `Discovery API <https://otupy.readthedocs.io/en/stable/_autosummary/otupy.apps.ctxd.html#api-service>`_
accepts only ``name``, ``loop``, ``frequency``, ``publishers`` and ``services``
in the start request. Keep the XBOM format, encoding, recursion and
logging settings in the ConfigMap.
