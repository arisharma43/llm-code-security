hash_link_ref(const uint8_t *link_ref, size_t length)
{
	return siphash_nocase(link_ref, length, sip_hash_key);
}