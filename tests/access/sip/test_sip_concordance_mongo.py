# -*- coding: utf-8 -*-
# ty: ignore[unresolved-attribute]
"""
Integration tests for SIP concordance models against MongoDB.

These exercise the MongoEngine `QuerySet.count()` and `first()` APIs used by
the SIP expression translator with PyMongo 4.
"""
from patzilla.access.sip.concordance import SipCountry, SipCpcClass, SipIpcClass


def test_sip_country_queries(mongo_db):
    SipCountry(ccid=1, cc="DE").save()
    SipCountry(ccid=2, cc="FR").save()

    assert SipCountry.objects().count() == 2
    assert SipCountry.objects(cc="DE").count() == 1
    assert SipCountry.objects(cc="DE").first().ccid == 1
    assert SipCountry.objects(cc="US").first() is None


def test_sip_classification_queries(mongo_db):
    SipIpcClass(itid=1, ipc="G01F1/84").save()
    SipCpcClass(cpcid=1, cpc="G01F1/84").save()

    assert SipIpcClass.objects(ipc="G01F1/84").count() == 1
    assert SipIpcClass.objects(ipc="G01F1/84").first().itid == 1
    assert SipIpcClass.objects(ipc="A01B1/00").first() is None

    assert SipCpcClass.objects(cpc="G01F1/84").count() == 1
    assert SipCpcClass.objects(cpc="G01F1/84").first().cpcid == 1
    assert SipCpcClass.objects(cpc="A01B1/00").first() is None
