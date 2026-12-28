Deploy the XBOM actuator on Kubernetes
======================================

This walkthrough runs one MIRANDA Connector in ``kube-system``. An OpenC2
Producer sends a query to the connector, which loads the ``xbom-kubernetes``
actuator for the ``x-xbom`` profile. The actuator reads the Kubernetes API
and returns inventory information for the configured namespaces.

The Pod runs in ``kube-system`` for this demo. A ClusterRoleBinding gives
the actuator its cluster-wide access. You can therefore discover workloads
in another namespace without installing a connector there.

.. warning::

   Use an isolated demo cluster. The template exposes plain HTTP on TCP
   port ``30980`` on cluster nodes. Restrict access to trusted Producers
   before deployment. The role can read ConfigMaps throughout the cluster,
   which may contain sensitive application data.

Use a Bash shell and a recent ``kubectl`` configured for the target cluster.
You need permission to grant the RBAC rules below, create and read the
ServiceAccount token Secret and deploy resources in ``kube-system``. This procedure assumes a fresh
installation with NodePort ``30980`` available and no other Pods matching
``role: actuator`` in that namespace.

Save the following files in the same private directory outside the repository. Run each command
from that directory.

Create the ServiceAccount
-------------------------

The actuator uses the identity ``xbom-service`` to authenticate to the Kubernetes API.

Save the following manifest as ``service-account.yaml``.

.. code-block:: yaml

   apiVersion: v1
   kind: ServiceAccount
   metadata:
     name: xbom-service
     namespace: kube-system

.. code-block:: bash

   kubectl apply -f service-account.yaml

Create the ClusterRole
----------------------

The role grants read access to the resources used for discovery. Each rule
groups resources by Kubernetes API group.

Save the following manifest as ``cluster-role.yaml``.

.. code-block:: yaml

   apiVersion: rbac.authorization.k8s.io/v1
   kind: ClusterRole
   metadata:
     name: xbom-role
   rules:
     - apiGroups: [""]
       resources:
         - componentstatuses
         - configmaps
         - endpoints
         - events
         - namespaces
         - nodes
         - persistentvolumeclaims
         - persistentvolumes
         - pods
         - replicationcontrollers
         - resourcequotas
         - serviceaccounts
         - services
       verbs: ["get", "list"]
     - apiGroups: ["apps"]
       resources: [daemonsets, deployments, replicasets]
       verbs: ["get", "list"]
     - apiGroups: ["batch"]
       resources: [jobs]
       verbs: ["get", "list"]

.. code-block:: bash

   kubectl apply -f cluster-role.yaml

Bind the ClusterRole to the ServiceAccount
------------------------------------------

The binding grants ``xbom-service`` the permissions of ``xbom-role`` across
the cluster. The subject namespace identifies the ServiceAccount.

Save the following manifest as ``cluster-role-binding.yaml``.

.. code-block:: yaml

   apiVersion: rbac.authorization.k8s.io/v1
   kind: ClusterRoleBinding
   metadata:
     name: xbom-cluster-role-binding
   subjects:
     - kind: ServiceAccount
       name: xbom-service
       namespace: kube-system
   roleRef:
     apiGroup: rbac.authorization.k8s.io
     kind: ClusterRole
     name: xbom-role

.. code-block:: bash

   kubectl apply -f cluster-role-binding.yaml

Create a long-lived ServiceAccount token
----------------------------------------

Save the following manifest as ``secret.yaml``. The annotation identifies
the ServiceAccount created above. The Secret and the ServiceAccount must
belong to the same namespace.

.. code-block:: yaml

   apiVersion: v1
   kind: Secret
   metadata:
     name: xbom-service-token
     namespace: kube-system
     annotations:
       kubernetes.io/service-account.name: xbom-service
   type: kubernetes.io/service-account-token

.. code-block:: bash

   kubectl apply -f secret.yaml

The Kubernetes token controller populates the Secret asynchronously.
Allow a few seconds for the token and the cluster CA certificate to appear.
This `long-lived ServiceAccount token <https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/#manually-create-a-long-lived-api-token-for-a-serviceaccount>`_
has no scheduled expiry. Deleting the token Secret revokes it.

Fill in the deployment template
-------------------------------

Copy `xbom-actuator.yaml.tmpl <https://github.com/mattereppe/otupy/blob/main/manifests/k8s/xbom-actuator.yaml.tmpl>`_
from ``manifests/k8s/`` in the otupy repository to the private working
directory as ``xbom-actuator.yaml``. Edit only the copy. Keep the existing
ConfigMaps, Service, StatefulSet and volume mounts.

.. warning::

   The template copies the long-lived token into the ``xbom-config``
   ConfigMap. Anyone who can read that ConfigMap or the completed manifest
   can use the actuator's cluster-wide permissions. Use a private terminal,
   restrict access to both resources and keep the populated file out of Git.

API token
~~~~~~~~~

Retrieve the token from the Secret. Kubernetes encodes Secret data in
Base64. The commands below use GNU Base64. On macOS, use ``base64 -D``
in place of ``base64 -d`` in both commands.

.. code-block:: bash

   kubectl -n kube-system get secret xbom-service-token \
     -o jsonpath='{.data.token}' | base64 -d
   printf '\n'

In the ``xbom-config`` ConfigMap, locate ``xbom-kubernetes.yaml`` and replace
``<secret>`` in the following line with the decoded token. Keep the quotes
and paste the token as one line without a ``Bearer`` prefix.

.. code-block:: yaml

   api_key: "<secret>"

CA certificate
~~~~~~~~~~~~~~

Retrieve the CA certificate from the same Secret. The backslash in
the JSONPath expression escapes the dot in the key ``ca.crt``.

.. code-block:: bash

   kubectl -n kube-system get secret xbom-service-token \
     -o jsonpath='{.data.ca\.crt}' | base64 -d

In the ``kubernetes-ca-cert`` ConfigMap, replace the **entire** example
certificate under ``kubernetes.crt: |``, including the existing BEGIN and
END lines, with the complete PEM output. Indent every line by four spaces
as shown below. If the output contains several certificates, keep them all.

.. code-block:: yaml

   data:
     kubernetes.crt: |
       -----BEGIN CERTIFICATE-----
       <certificate body>
       -----END CERTIFICATE-----

Leave ``config.cacert`` set to ``/etc/ssl/certs/kubernetes.crt``. The
StatefulSet mounts the certificate at this path inside the container.

Cluster and actuator settings
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

* In ``connector-config``, replace ``<public domain of cluster>`` in the
  connector identifier, for example ``connector@demo.example.org``.
* In ``xbom-config``, use the same cluster name for the actuator instance
  and ``asset_id``, for example ``xbom-kubernetes-demo``. Set ``owner`` to
  the operator's identifier.
* Set ``auth.host`` to the Kubernetes API URL reachable from the Pod.
  Use an address covered by the server certificate and the correct HTTPS
  port, for example ``https://kubernetes.default.svc:443`` for the
  in-cluster API Service.
* Set ``config.dns`` to the internal cluster DNS suffix. Under ``config.cni``,
  set ``cluster-cidr`` to the Pod network and ``service-cluster-ip-range``
  to the Service network, both in CIDR notation.
* Replace the sample entry in ``namespaces`` with the namespaces to discover.
  This list filters discovery without limiting the ServiceAccount's permissions.
* For a standalone demo, omit the example ``peers`` section. If a peer is
  used, supply its DNS domain in ``service_sid`` and its hostname and port
  in ``consumer``. Match the profile and asset ID to that peer.

Deploy the XBOM actuator
------------------------

Apply the completed manifest to create the three ConfigMaps, the Service
and the StatefulSet in ``kube-system``.

.. code-block:: bash

   kubectl apply -f xbom-actuator.yaml

With the template defaults, the Service forwards OpenC2 requests from
``http://<node-address>:30980/.well-known/openc2`` to the connector on
port ``8080``.
