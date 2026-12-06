from mongodb_gridfs_beaker import MongoDBGridFSNamespaceManager, log, pickle


_gridfs_backend_patched = False


def _to_text_key(key):
    """
    Beaker encodes cache keys as bytes before handing them to the namespace
    manager. Recent PyMongo/GridFS versions reject byte filenames, so decode
    the key again.
    """
    if isinstance(key, bytes):
        return key.decode("ascii", "backslashreplace")
    return key


def patch_gridfs_backend():
    global _gridfs_backend_patched

    if _gridfs_backend_patched:
        return
    _gridfs_backend_patched = True

    # Monkey patch 3rd party class to fix runtime error
    MongoDBGridFSNamespaceManager.lock_dir = None  # ty: ignore[invalid-attribute-access]

    # Monkey patch "set_value" method after upgrade to Beaker-1.9.0 to accept the "expiretime" argument.
    def set_value(self, key, value, expiretime=None):
        key = _to_text_key(key)
        query = {'namespace': self.namespace, 'filename': key}
        log.debug("[MongoDBGridFS %s] Set Key: %s" % (self.gridfs, query))

        try:
            value = pickle.dumps(value)
        except:
            log.exception("[MongoDBGridFS] Failed to pickle value.")
            return None

        mongo, gridfs = self.gridfs
        self.__delitem__(key)
        gridfs.put(value, **query)

    MongoDBGridFSNamespaceManager.set_value = set_value

    # Normalize keys when reading and deleting values, too.
    get_file_for_key = MongoDBGridFSNamespaceManager._get_file_for_key

    def get_file_for_key_normalized(self, key):
        return get_file_for_key(self, _to_text_key(key))

    MongoDBGridFSNamespaceManager._get_file_for_key = get_file_for_key_normalized

    files_ids = MongoDBGridFSNamespaceManager.files_ids

    def files_ids_normalized(self, key):
        return files_ids(self, _to_text_key(key))

    MongoDBGridFSNamespaceManager.files_ids = files_ids_normalized
