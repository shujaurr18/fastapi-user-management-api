from fastapi import BackgroundTasks
from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.params import Query
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from starlette.responses import FileResponse
from database import engine, Base, get_db
from models import Post, User
from schemas import PostCreate, PostResponse, PostUpdate, UserCreate, UserUpdate, UserResponse, LoginRequest, TokenResponse
from security import (
    create_access_token,
    decode_access_token,
    hash_password,
    oauth2_scheme,
    verify_password,
)
from fastapi import UploadFile, File
from pathlib import Path
from uuid import uuid4
from email_service import send_welcome_email
UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)
app = FastAPI(title="User Management API")

# Create database tables
Base.metadata.create_all(bind=engine)


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
):
    token = credentials.credentials
    payload = decode_access_token(token)

    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = payload.get("sub")
    if not user_id or not str(user_id).isdigit():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = db.query(User).filter(User.id == int(user_id)).first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user

def get_admin_user(
    current_user: User = Depends(get_current_user)
):
    if current_user.role != "admin":
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="You are not allowed to access this resource")
    return current_user


@app.post("/upload")
async def upload_file(file: UploadFile = File(...)):

    allowed_extensions = {".jpg", ".jpeg", ".png", ".pdf"}

    extension = Path(file.filename or "").suffix.lower()

    if extension not in allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail="File type not allowed"
        )

    content = await file.read(5 * 1024 * 1024 + 1)

    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail="File size must be under 5MB"
        )

    filename = f"{uuid4().hex}{extension}"

    file_path = UPLOAD_DIR / filename
    file_path.write_bytes(content)

    await file.close()

    return {
        "filename": filename,
        "message": "File uploaded successfully"
    }

# 1. CREATE USER
@app.post("/users", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_user(request: UserCreate, db: Session = Depends(get_db)):
    new_user = User(
        name=request.name,
        email=request.email,
        age=request.age,
        password=hash_password(request.password),
    )
    db.add(new_user)
    try:
        db.commit()
        db.refresh(new_user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Email already exists",
        )
    return new_user


# LOGIN — simple JSON: email + password → token
@app.post("/login", response_model=TokenResponse)
def login_user(request: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == request.email).first()
    if not user or not verify_password(request.password, user.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token = create_access_token(data={"sub": str(user.id)})
    return TokenResponse(access_token=access_token, token_type="bearer")



# Current user (keep BEFORE /users/{user_id})
@app.get("/users/me", response_model=UserResponse)
def get_my_profile(current_user: User = Depends(get_current_user)):
    return current_user


# 2. GET ALL USERS

@app.get("/users", response_model=list[UserResponse])
def get_users(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_admin_user)
):
    return db.query(User).all()
# 3. GET SINGLE USER
@app.get("/users/{user_id}", response_model=UserResponse)
def get_user(user_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="User not found")
    if current_user.role != "admin" and user.id != current_user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="You are not allowed to access this user")
    return user


# 4. UPDATE USER (PATCH)
@app.patch("/users/{user_id}", response_model=UserResponse)
def update_user(
    user_id: int,
    request: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    update_data = request.model_dump(exclude_unset=True, exclude_none=True)
    
    if not update_data:
     raise HTTPException(
        status_code=400,
        detail="No fields provided for update"
    )

    if "role" in update_data and current_user.role != "admin":
     raise HTTPException(
        status_code=403,
        detail="Only admin can change user role"
    )

    if current_user.role != "admin" and user.id != current_user.id:
        raise HTTPException(
        status_code=403,
        detail="You are not allowed to update this user"
    )

    if "password" in update_data:
        update_data["password"] = hash_password(update_data["password"])
    for field, value in update_data.items():
        setattr(user, field, value)

    try:
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Email already exists")

    return user


# 5. DELETE USER
@app.delete("/users/{user_id}")
def delete_user(user_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if current_user.role != "admin" and user.id != current_user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="You are not allowed to delete this user")
    db.delete(user)
    db.commit()
    return {"message": "User deleted successfully"}



@app.get("/posts/me", response_model=list[PostResponse])
def get_my_posts(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return db.query(Post).filter(
        Post.user_id == current_user.id
    ).all()

# 6. CREATE POST
@app.post(
    "/posts",
    response_model=PostResponse,
    status_code=status.HTTP_201_CREATED
)
def create_post(
    request: PostCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    new_post = Post(
        title=request.title,
        content=request.content,
        user_id=current_user.id
    )

    try:
        db.add(new_post)
        db.commit()
        db.refresh(new_post)

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Database error while creating post"
        )

    return new_post

@app.get("/posts", response_model=list[PostResponse])
def get_posts(
    q: str | None = Query(default=None, min_length=1, max_length=100),
    sort_by: str = Query(default="id"),
    sort_order: str = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = db.query(Post)

    # Search
    if q:
        query = query.filter(Post.title.ilike(f"%{q}%"))

    # Validate sorting
    if sort_by not in ["id", "title"]:
        raise HTTPException(status_code=400, detail="Invalid sort field")

    if sort_order not in ["asc", "desc"]:
        raise HTTPException(status_code=400, detail="Invalid sort order")

    # Sort
    sort_column = Post.id if sort_by == "id" else Post.title

    if sort_order == "asc":
        query = query.order_by(sort_column.asc())
    else:
        query = query.order_by(sort_column.desc())

    # Pagination
    skip = (page - 1) * limit

    return query.offset(skip).limit(limit).all()
# 8. GET SINGLE POST

@app.get("/posts/{post_id}", response_model=PostResponse)
def get_post(
    post_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    post = db.query(Post).filter(Post.id == post_id).first()

    if not post:
        raise HTTPException(
            status_code=404,
            detail="Post not found"
        )

    return post

@app.get("/users/{user_id}/posts", response_model=list[PostResponse])
def get_user_posts(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    user = db.query(User).filter(User.id == user_id).first()

    if not user:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )

    

    posts = db.query(Post).filter(Post.user_id == user_id).all()

    return [PostResponse.model_validate(post) for post in posts]



# 9. UPDATE POST
@app.patch("/posts/{post_id}", response_model=PostResponse)
def update_post(
    post_id: int,
    request: PostUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    post = db.query(Post).filter(Post.id == post_id).first()

    if not post:
        raise HTTPException(status_code=404, detail="Post not found")

    if current_user.role != "admin" and post.user_id != current_user.id:
        raise HTTPException(
            status_code=403,
            detail="You are not allowed to update this post"
        )

    update_data = request.model_dump(
        exclude_unset=True,
        exclude_none=True
    )

    if not update_data:
        raise HTTPException(
            status_code=400,
            detail="No fields provided for update"
        )

    for field, value in update_data.items():
        setattr(post, field, value)

    try:
        db.commit()
        db.refresh(post)
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Database error while updating post"
        )

    return post

    

# 10. DELETE POST
@app.delete("/posts/{post_id}")
def delete_post(post_id:int,db:Session=Depends(get_db),current_user:User=Depends(get_current_user)):
    post=db.query(Post).filter(Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    if current_user.role != "admin" and post.user_id != current_user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="You are not allowed to delete this post")
    db.delete(post)
    db.commit()
    return {"message": "Post deleted successfully"}



@app.get("/files/{filename}")
def download_file(filename: str):

    file_path = UPLOAD_DIR / filename

    if not file_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="File not found"
        )

    return FileResponse(
        path=file_path,
        filename=filename
    )
def send_welcome_notification(email: str):
    with open("notifications.log", "a") as file:
        file.write(f"Welcome notification sent to {email}\n")
@app.post("/test-background")
def test_background(
    background_tasks: BackgroundTasks,
    email: str
):
    background_tasks.add_task(
        send_welcome_notification,
        email
    )

    return {
        "message": "Request completed. Notification processing started."
    }

@app.post("/test-email")
async def test_email(
    background_tasks: BackgroundTasks,
    email: str
):
    background_tasks.add_task(send_welcome_email, email)

    return {
        "message": "Email has been queued"
    }