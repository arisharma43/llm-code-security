snmp_message_encode(unsigned char *out, uint32_t *out_len, snmp_header_t *header,
                    snmp_varbind_t *varbinds, uint32_t varbind_num)
{
  snmp_varbind_t *varbind;
  uint32_t original_out_len, last_out_len;
  int8_t i;

  original_out_len = *out_len;
  for(i = varbind_num - 1; i >= 0; i--) {
    varbind = &varbinds[i];

    last_out_len = *out_len;

    switch(varbind->value_type) {
    case BER_DATA_TYPE_INTEGER:
      out = snmp_ber_encode_integer(out, out_len, varbind->value.integer);
      break;
    case SNMP_DATA_TYPE_TIME_TICKS:
      out = snmp_ber_encode_unsigned_integer(out, out_len, varbind->value_type, varbind->value.integer);
      break;
    case BER_DATA_TYPE_OCTET_STRING:
      out = snmp_ber_encode_string_len(out, out_len, varbind->value.string.string, varbind->value.string.length);
      break;
    case BER_DATA_TYPE_OID:
      out = snmp_oid_encode_oid(out, out_len, varbind->value.oid);
      break;
    case BER_DATA_TYPE_NULL:
    case SNMP_DATA_TYPE_NO_SUCH_INSTANCE:
    case SNMP_DATA_TYPE_END_OF_MIB_VIEW:
      out = snmp_ber_encode_null(out, out_len, varbind->value_type);
      break;
    default:
      return NULL;
    }

    out = snmp_oid_encode_oid(out, out_len, varbind->oid);
    out = snmp_ber_encode_length(out, out_len, ((*out_len - last_out_len) & 0xFF));
    out = snmp_ber_encode_type(out, out_len, BER_DATA_TYPE_SEQUENCE);
  }

  out = snmp_ber_encode_length(out, out_len, ((*out_len - original_out_len) & 0xFF));
  out = snmp_ber_encode_type(out, out_len, BER_DATA_TYPE_SEQUENCE);

  if(header->pdu_type == SNMP_DATA_TYPE_PDU_GET_BULK) {
    out = snmp_ber_encode_integer(out, out_len, header->error_index_max_repetitions.max_repetitions);
    out = snmp_ber_encode_integer(out, out_len, header->error_status_non_repeaters.non_repeaters);
  } else {
    out = snmp_ber_encode_integer(out, out_len, header->error_index_max_repetitions.error_index);
    out = snmp_ber_encode_integer(out, out_len, header->error_status_non_repeaters.error_status);
  }
  out = snmp_ber_encode_integer(out, out_len, header->request_id);

  out = snmp_ber_encode_length(out, out_len, ((*out_len - original_out_len) & 0xFF));
  out = snmp_ber_encode_type(out, out_len, header->pdu_type);

  out = snmp_ber_encode_string_len(out, out_len, header->community.community, header->community.length);
  out = snmp_ber_encode_integer(out, out_len, header->version);

  out = snmp_ber_encode_length(out, out_len, ((*out_len - original_out_len) & 0xFF));
  out = snmp_ber_encode_type(out, out_len, BER_DATA_TYPE_SEQUENCE);

  return out;
}