import copy
import logging

from otupy import Encoders, ArrayOf, DateTime

from otupy.models.ctxd import Service, Link, Consumer
from otupy.models.xbom.xbom import Xbom
from otupy.profiles.xbom import XbomFormat, XbomEncoding
from otupy.models.xbom.ctxd.ctxd import Ctxd
from otupy.models.xbom.ctxd.service_data import ServiceData
from otupy.models.xbom.ctxd.link_data import LinkData

logger = logging.getLogger(__name__)

# TODO: Use miranda official repository
JSONSCHEMA="https://github.com/mattereppe/otupy/blob/discovery/schemas/json/ctxd/ctxd-v2.0.json"

class CtxdXbom(Xbom):
	""" Otupy native Xbom format

		The Ctxd Xbom format is directly mapped to the otupy ctxd data model.
		It makes use of otupy encoding method for serialization. 
		
		The definition of the Ctxd Xbom format is given with a JSON schema:
		https://github.com/mattereppe/otupy/blob/discovery/schemas/json/ctxd/ctxd-v2.0.json
	"""

	format = XbomFormat.ctxd

	@classmethod
	def create(cls, services: ArrayOf(Service) = None, links: ArrayOf(Link) = None, consumer: Consumer=None) -> any:
		""" Create the Xbom

			Creates a Ctxd Xbom from the list of Services and Links.
			discards a previously created Xbom.

			:param services: A list of otupy ``Service``.
			:param links: A list of otupy ``Link``.
			:param consumer: The actuator that is generating this Xbom.
			:return: Return the Xbom created.
		"""

		# Do not put the following as default arguments: they are evaluated only once
		# and the list is the same for multiple instances!!!
		if services is None:
			services = []
		if links is None:
			links = []

		xbom = Ctxd()
		xbom['services'] = ArrayOf(ServiceData)()
		xbom['links'] = ArrayOf(LinkData)()
		for s in services:
			xbom['services'].append(ServiceData(service=copy.deepcopy(s), source=copy.deepcopy(consumer)))
		for l in links:
			xbom['links'].append(LinkData(link=l, source=consumer))
		
		xbom['date'] = DateTime()
		try:
			xbom['creator'] = consumer.actuator['asset_id'] + "@" + str(consumer.host)
		except:
			xbom['creator'] = "unkwnon"
		xbom['jsonschema'] = JSONSCHEMA

		return cls( [xbom] )


	def merge(self, creator: str = "Xbom merger", timestamp: int = None, version: int = None) -> any:
		""" Merge Xboms

			Move all elements into the first one. No explicit merging or editing or elements is done (yet).
			
			:param creator: An identifier of the process/user that merged the xboms. 
			:param timestamp: Unix timestamp to set (current time if not provided).
			:param version: Version number. Not used in the current implementation.
		"""
		for x in self.xboms[1:]:
			for c in 'services', 'links':
				for o in x[c]:
					self.xboms[0][c].append(o)

		del self.xboms[1:]

		self.xboms[0]['creator'] = creator
		if timestamp is None:
			timestamp = DateTime()
		# No version number in the current ctxd schema.

		return self.xboms[0]


	def serialize(self, encoding: XbomEncoding) -> list[str]:
		""" Serialize the Xbom

			Serializes the Xbom in the provided encoding scheme.
			If no Xbom has been previously generated, should return an empty string.

			:param encoding: The serialization scheme to be used. 
			:return: A string containing the encoded Xbom.
		"""
		res = []
		encoder = Encoders[encoding.name].value
		for x in self.xboms:
			res.append( encoder.encode(x) )

		return res


	def deserialize(self, xboms: list[str], encoding: XbomEncoding) -> any:
		""" Deserialize a Xbom list

			Deserialises a Xbom, stores it internally and returns the Xbom in its
			format, using the class registered in otupy for that format. 
			Any Xbom previously created, loaded, or deserialized is dropped.

			:param xbom: The encoded Xbom.
			:param encoding: The serialization method used to encode the provided Xbom.
			:return: The Xbom in its native format.
		"""
		encoder = Encoders[encoding.name].value
		for x in xboms:
			self.xboms.append( encoder.decode(x, Ctxd) )

		return self.xboms

	def get_refs(self):
		""" Retrieve additional consumers from links 
	
			:return: A list of consumers found in the links' peers
		"""
		consumers = []
		for x in self.xboms:
			for l in x['links']:
				if l.link.peers:
					for p in l.link.peers:
						if p.consumer:
							new_consumer = vars(p.consumer)
							if new_consumer not in consumers:
								consumers.append(new_consumer)
						
		return consumers

	def summary(self) -> str:
		""" A summary of the ctxd content, mostly for Debug purposes """
		res = ""
		try:
			tot_services = 0
			tot_links = 0
			for x in self.xboms:
				res += "bom: " + x.metadata.component.bom_ref if x.metadata and x.metadata.component else " unknown\n"
				for item in x.get('services', []):
					sub=""
					if item.service.subservices is not None:
						for s in item.service.subservices:
							sub+=str(s)+","
					res = res + f"\tService: {item.service.sid} [{item.service.name}] {{{sub}}}\n"
					tot_services = tot_services+1
				for item in x.get('links', []):
					peers=""
					if item.link.peers is not None:
						for p in item.link.peers:
							peers+=str(p.sid)+"@"+str(p.consumer)+" ["+str(p.role)+"], "
					res = res + f"\tLink: {item.link.sid} [{item.link.role}] -- ({item.link.link_type}) --> {peers}\n"
					tot_links = tot_links+1
				res = res + f"\t *** Found {tot_services} service(s), {tot_links} link(s)\n"
		except Exception as e:
			logger.error("Unable to summarize bom content: %s", e)
			res = "No service/link found!"
		return res

