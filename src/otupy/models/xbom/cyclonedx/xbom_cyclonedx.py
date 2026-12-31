import copy
import logging
import datetime

import otupy 
import otupy.models.ctxd as ctxd

from otupy.models.xbom.xbom import Xbom
from otupy.profiles.xbom import XbomFormat, XbomEncoding
from otupy.models.xbom.cyclonedx.cyclonedx_builder import CdxBuilder


from typing import Any, List

logger = logging.getLogger(__name__)


class CyclonedxXbom(Xbom):
	""" Cyclonedx Xbom format

		This class maps the Xbom interface to Cyclone DX operations.	
	"""

	format = XbomFormat.cyclonedx

	@classmethod
	def create(cls, services: otupy.ArrayOf(ctxd.Service) = None, 
						links: otupy.ArrayOf(ctxd.Link) = None, 
						consumer: ctxd.Consumer=None
					) -> any:
		""" Create the Xbom

			Creates a Cyclone DX Xbom from the list of Services and Links.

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

		return cls( [CdxBuilder().from_ctxd(services, links, consumer)] )

	def merge(self, creator: str = "Xbom merger", timestamp: int = None, version: int = None) -> any:
		""" Merge Xboms

			Move all elements into the first one. No explicit merging or editing or elements is done (yet).
			
			:param creator: An identifier of the process/user that merged the xboms. 
			:param timestamp: Unix timestamp to set (current time if not provided).
			:param version: Version number. Not used in the current implementation.
		"""
		logger.warn("Best-effort merging for cyclonedx: a more accurate implementation is needed")

		if timestamp is None:
			timestamp = int(datetime.datetime.now(UTC).timestamp())
		if version is None:
			Xbom.version = version = Xbom.version + 1

		merged_bom = CdxBuilder().merge(*self.xboms, creator=creator, timestamp=timestamp, version=version)
		
		self.xboms[0] = merged_bom
		del self.xboms[1:]

		return self.xboms


	def serialize(self, encoding: XbomEncoding) -> list[str]:
		""" Serialize the Xbom

			Serializes the Xbom in the provided encoding scheme.
			If no Xbom has been previously generated, should return an empty string.

			:param encoding: The serialization scheme to be used. 
			:return: A string containing the encoded Xbom.
		"""
		res = []

		match encoding:
			case XbomEncoding.json:
				for x in self.xboms:
					res.append( CdxBuilder().to_json(x) )
			case _:
				logger.error(f"Serialization for format {encoding} is not implemented.")

		return res



	def deserialize(self, xboms: list[str], encoding: XbomEncoding) -> any:
		""" Deserialize a Xbom list

			Deserialises a Xbom list, stores it internally and returns the Xbom in its
			format, using the class registered in otupy for that format. 
			Any Xbom previously created, loaded, or deserialized is dropped.

			:param xbom: The encoded Xbom.
			:param encoding: The serialization method used to encode the provided Xbom.
			:return: The Xbom in its native format.
		"""
		match encoding:
			case XbomEncoding.json:
				for x in xboms:
					self.xboms.append( CdxBuilder().from_json(x) )
			case _:
				raise NotImplementedError(f"Deserialization for format {type(self).format} is not implemented.")

		return self.xboms

	def get_refs(self) -> list:
		""" Retrieve list of consumers

			Returns the list of consumers serving peers in existing links.
		"""
		logger.warn("Discovery of consumers not supported for CycloneDX format")

		return []

	def summary(self) -> str:

		res = ""
		for x in self.xboms:
			res = res + "Bom: " + str(x.metadata.component.bom_ref) if x.metadata and x.metadata.component else "Unknown root component" + "\n"
			if len(x.components):
				res = res + f"Components ({len(x.components)})\n"
				for c in x.components:
					res = res + f"\t" + str(c.bom_ref) + "\n"
			if len(x.services):
				res = res + f"Services ({len(x.services)})\n"
				for s in x.services:
					res = res + f"\t" + str(s.bom_ref) + "\n"
			if len(x.dependencies):
				res = res + f"Dependencies ({len(x.dependencies)})\n"
				for d in x.dependencies:
					res = res + f"\t{str(d.ref)}: {d.dependencies}\n"
		
		return res



	def __repr__(self):
		res = f"Xbom(format={format}"
		if len(self.xboms) == 0:
			res += ", bom=None"
		for x in self.xboms:
			res = res + f", bom=({len(x.services)} services, {len(x.components)} components)"
		res += ")"

		return res


	def __str__(self):
		return self.__repr__()
