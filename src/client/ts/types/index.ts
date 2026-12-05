export type User = {
    /**
    key = db.Column(db.Integer, primary_key=True)
    id = db.Column(db.String(15), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    password = db.Column(db.String(128), nullable=False,) # sha512 (128 chars)
     */
    key: number,
    id: string,
    name: string,
    is_magic_user?: boolean,
}

export type PictureBook = {
    /**
    key = db.Column(db.Integer, primary_key=True)
    user_key = db.Column(db.Integer, db.ForeignKey('user.key'), nullable=False)
    title = db.Column(db.String, nullable=False)
    hero = db.Column(db.String, nullable=False)
    user_story = db.Column(db.String, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), sever_default=db.func.now())
     */
    key: number,
    user_key: number,
    title: string,
    hero: string,
    user_story: string,
    created_at: string,
    pages: Page[],
    user?: User,
    is_complete?: boolean,
}

export type Page = {
    /**
    key = db.Column(db.Integer, primary_key=True)
    book_key = db.Column(db.Integer, db.ForeignKey('picture_book.key'), nullable=False)
    page_number = db.Column(db.String)
    story = db.Column(db.String)
    prompt = db.Column(db.String)
    image_url = db.Column(db.String)
     */
    key: number,
    book_key: number,
    page_number: string,
    story: string,
    prompt: string,
    image_url: string,
    imageUrl?: string,
}

export type ViewMode = 'new' | 'picturebook' | 'imageonly' | 'chat'

export type AdminViewMode = 'admin' | 'general'

export type ChatMessage = {
    role: 'user' | 'assistant',
    content: string,
}

export type VideoJob = {
    status: string,
    progress: number,
    message?: string,
    download_url?: string,
}
