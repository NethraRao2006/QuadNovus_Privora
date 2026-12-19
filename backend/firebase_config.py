def initialize_firebase(storage_bucket=""):
    import firebase_admin
    from firebase_admin import auth, credentials, firestore, storage

    if firebase_admin._apps:
        app = firebase_admin.get_app()
    else:
        credential = credentials.ApplicationDefault()
        options = {"storageBucket": storage_bucket} if storage_bucket else None
        app = firebase_admin.initialize_app(credential, options)
    return {
        "auth": auth,
        "firestore": firestore.client(app=app),
        "bucket": storage.bucket(app=app) if storage_bucket else None,
    }

